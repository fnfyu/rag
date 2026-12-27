from __future__ import annotations

import asyncio
from types import SimpleNamespace
import unittest

from claim_audit import _units, audit_answer
from research import ResearchEngine, _complex_question


class ResearchAndClaimAuditTests(unittest.TestCase):
    def test_complex_question_routing(self) -> None:
        self.assertTrue(_complex_question("对比方案 A 和方案 B 的性能差异"))
        self.assertTrue(_complex_question("Explain the dependency trade-off between X and Y"))
        self.assertFalse(_complex_question("健康检查接口的路径是什么？"))

    def test_claim_audit_units_attach_trailing_citations(self) -> None:
        answer = "检索采用混合策略。[S1][S2]重排模型按需加载。[S3]"
        units = _units(answer)
        self.assertEqual(len(units), 2)
        self.assertEqual(units[0]["citation_ids"], ["S1", "S2"])
        self.assertEqual(units[1]["citation_ids"], ["S3"])

    def test_claim_audit_without_llm_returns_degraded_unavailable(self) -> None:
        report = asyncio.run(
            audit_answer(
                llm=None,
                answer="混合检索使用 RRF 融合向量与 BM25。[S1]",
                sources=[{"id": "S1", "content": "混合检索使用 RRF 融合向量与 BM25。"}],
            )
        )
        self.assertEqual(report["status"], "unavailable")
        self.assertEqual(len(report["claims"]), 1)
        self.assertEqual(report["claims"][0]["verdict"], "insufficient")

    def test_research_engine_respects_token_budget(self) -> None:
        settings = SimpleNamespace(
            research_planning_token_budget=10,
            research_model_timeout_seconds=5.0,
            research_max_tasks=3,
        )
        service = SimpleNamespace(settings=settings, llm=None)
        engine = ResearchEngine(service)
        engine._deadline = 10**12
        with self.assertRaises(Exception) as ctx:
            asyncio.run(engine._json("instruction", {"question": "a" * 200}))
        self.assertIn("token_budget", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
