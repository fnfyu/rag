from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import time
import unittest

from langchain_core.documents import Document

from retrieval import CrossEncoderReranker, HybridRetriever, RetrievalCache


class _StubRetriever:
    def __init__(self, docs: list[Document] | None = None, *, delay: float = 0.0, fail: bool = False) -> None:
        self.docs = docs or []
        self.delay = delay
        self.fail = fail
        self.calls = 0

    def invoke(self, _query: str) -> list[Document]:
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if self.fail:
            raise RuntimeError("boom")
        return list(self.docs)


class RetrievalAndCacheTests(unittest.TestCase):
    def test_parallel_hybrid_rrf_fuses_and_deduplicates_documents(self) -> None:
        doc_a = Document(page_content="alpha", metadata={"chunk_id": "c1", "source": "s1"})
        doc_b = Document(page_content="beta", metadata={"chunk_id": "c2", "source": "s1"})
        doc_c = Document(page_content="gamma", metadata={"chunk_id": "c3", "source": "s2"})

        vector = _StubRetriever([doc_a, doc_b], delay=0.05)
        bm25 = _StubRetriever([doc_b, doc_c], delay=0.05)
        reranker = CrossEncoderReranker(None, top_k=3)

        with ThreadPoolExecutor(max_workers=2) as executor:
            retriever = HybridRetriever(
                vector_retriever=vector,
                lexical_retriever=bm25,
                candidate_k=5,
                final_k=3,
                rrf_k=60,
                reranker=reranker,
                parent_child_enabled=False,
                recall_executor=executor,
            )
            trace = retriever.retrieve_with_trace("test query", method="rrf", limit=3, expand_parent=False)

        self.assertEqual(trace.status, "success")
        self.assertEqual(trace.effective_method, "rrf")
        self.assertTrue(trace.parallel_recall)
        self.assertEqual(trace.result_count, 3)
        # c2 出现在双路召回中，RRF 得分最高
        self.assertEqual(trace.documents[0].metadata["chunk_id"], "c2")
        self.assertEqual(trace.documents[0].metadata["candidate_origin"], "vector+bm25")

    def test_partial_candidate_failure_degrades_explicitly(self) -> None:
        doc = Document(page_content="fallback text", metadata={"chunk_id": "c1", "source": "s1"})
        retriever = HybridRetriever(
            vector_retriever=_StubRetriever(fail=True),
            lexical_retriever=_StubRetriever([doc]),
            candidate_k=5,
            final_k=3,
            rrf_k=60,
            reranker=CrossEncoderReranker(None, top_k=3),
            parent_child_enabled=False,
        )
        trace = retriever.retrieve_with_trace("q", method="rrf", limit=3, expand_parent=False)
        self.assertEqual(trace.status, "fallback")
        self.assertEqual(trace.fallback_reason, "partial_candidate_failure")
        self.assertIn("vector_failed", trace.errors)
        self.assertEqual(trace.result_count, 1)

    def test_unconfigured_reranker_reports_effective_rrf(self) -> None:
        doc = Document(page_content="only", metadata={"chunk_id": "c1", "source": "s1"})
        retriever = HybridRetriever(
            vector_retriever=_StubRetriever([doc]),
            lexical_retriever=_StubRetriever([doc]),
            candidate_k=5,
            final_k=3,
            rrf_k=60,
            reranker=CrossEncoderReranker(None, top_k=3),
            parent_child_enabled=False,
        )
        trace = retriever.retrieve_with_trace("q", method="rerank", limit=3, expand_parent=False)
        self.assertEqual(trace.requested_method, "rerank")
        self.assertEqual(trace.effective_method, "rrf")
        self.assertEqual(trace.fallback_reason, "reranker_not_configured")

    def test_retrieval_cache_ttl_isolation_and_collection_invalidation(self) -> None:
        doc = Document(page_content="cached", metadata={"chunk_id": "c1", "source": "s1"})
        retriever = HybridRetriever(
            vector_retriever=_StubRetriever([doc]),
            lexical_retriever=_StubRetriever([doc]),
            candidate_k=5,
            final_k=3,
            rrf_k=60,
            reranker=CrossEncoderReranker(None, top_k=3),
            parent_child_enabled=False,
        )
        trace = retriever.retrieve_with_trace("q", method="rrf", limit=3, expand_parent=False)

        cache = RetrievalCache(max_size=8, ttl_seconds=0.15)
        key_a = ("col_a", "rrf", "q", 3, False)
        key_b = ("col_b", "rrf", "q", 3, False)

        self.assertIsNone(cache.get(key_a))
        cache.put(key_a, trace)
        cache.put(key_b, trace)

        hit = cache.get(key_a)
        self.assertIsNotNone(hit)
        assert hit is not None
        self.assertTrue(hit.cache_hit)
        # 校验克隆隔离：修改返回值不影响缓存内部状态
        hit.documents[0].metadata["chunk_id"] = "mutated"
        second_hit = cache.get(key_a)
        assert second_hit is not None
        self.assertEqual(second_hit.documents[0].metadata["chunk_id"], "c1")

        # 仅失效 col_a，不影响 col_b
        removed = cache.invalidate("col_a")
        self.assertEqual(removed, 1)
        self.assertIsNone(cache.get(key_a))
        self.assertIsNotNone(cache.get(key_b))

        # TTL 到期后自动失效
        time.sleep(0.18)
        self.assertIsNone(cache.get(key_b))
        stats = cache.stats()
        self.assertGreaterEqual(stats["hits"], 3)
        self.assertGreaterEqual(stats["misses"], 3)


if __name__ == "__main__":
    unittest.main()
