"""Benchmark parallel hybrid recall, LRU+TTL retrieval cache, and multithreaded QPS.

Runs retrieval only (no Ollama LLM calls) against the indexed evaluation corpus
and writes reproducible latency/throughput metrics to JSON.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import get_rag_service
from evaluation import load_dataset


def _percentiles(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)
    count = len(ordered)
    if count == 0:
        return {"avg": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}

    def pct(ratio: float) -> float:
        idx = min(count - 1, max(0, math.ceil(ratio * count) - 1))
        return ordered[idx]

    return {
        "avg": round(sum(ordered) / count, 3),
        "p50": round(pct(0.50), 3),
        "p95": round(pct(0.95), 3),
        "max": round(ordered[-1], 3),
    }


def _measure_serial_vs_parallel(service: Any, collection: str, queries: list[str]) -> dict[str, Any]:
    retriever = service.build_retriever(collection)

    # 预热一次，避免首次模型加载/分词缓存干扰延迟对比
    retriever.retrieve_with_trace(queries[0], method="rrf", limit=5, expand_parent=False)

    serial_ms: list[float] = []
    for query in queries:
        t0 = time.perf_counter()
        v_docs, _ = retriever._invoke_stage("vector", query, retriever.candidate_k)
        b_docs, _ = retriever._invoke_stage("bm25", query, retriever.candidate_k)
        retriever._rrf(v_docs, b_docs)
        serial_ms.append((time.perf_counter() - t0) * 1000)

    parallel_ms: list[float] = []
    for query in queries:
        t0 = time.perf_counter()
        retriever.retrieve_with_trace(query, method="rrf", limit=5, expand_parent=False)
        parallel_ms.append((time.perf_counter() - t0) * 1000)

    return {
        "queries": len(queries),
        "serial_rrf_ms": _percentiles(serial_ms),
        "parallel_rrf_ms": _percentiles(parallel_ms),
    }


def _measure_cache_speedup(service: Any, collection: str, queries: list[str]) -> dict[str, Any]:
    service._retrieval_cache.invalidate(collection)

    cold_ms: list[float] = []
    for query in queries:
        t0 = time.perf_counter()
        trace = service.retrieve_trace(query, collection, limit=5, method="rrf", expand_parent=False, use_cache=True)
        cold_ms.append((time.perf_counter() - t0) * 1000)
        assert not trace.cache_hit

    warm_ms: list[float] = []
    for query in queries:
        t0 = time.perf_counter()
        trace = service.retrieve_trace(query, collection, limit=5, method="rrf", expand_parent=False, use_cache=True)
        warm_ms.append((time.perf_counter() - t0) * 1000)
        assert trace.cache_hit

    cold_stats = _percentiles(cold_ms)
    warm_stats = _percentiles(warm_ms)
    speedup = round(cold_stats["avg"] / warm_stats["avg"], 1) if warm_stats["avg"] > 0 else 0.0
    return {
        "queries": len(queries),
        "cold_ms": cold_stats,
        "warm_cache_hit_ms": warm_stats,
        "avg_speedup_x": speedup,
        "cache_stats": service._retrieval_cache.stats(),
    }


def _measure_concurrency(
    service: Any,
    collection: str,
    queries: list[str],
    worker_counts: list[int],
    requests_per_level: int,
) -> dict[str, Any]:
    results: dict[str, Any] = {}
    workload = [queries[i % len(queries)] for i in range(requests_per_level)]

    for workers in worker_counts:
        # 混合流量：先清空缓存，使前 25% 为冷请求，其余 75% 模拟热点重复查询
        service._retrieval_cache.invalidate(collection)
        latencies: list[float] = []
        errors = 0

        def run_one(query: str) -> float:
            t0 = time.perf_counter()
            trace = service.retrieve_trace(query, collection, limit=5, method="rrf", expand_parent=False, use_cache=True)
            if trace.status == "failed":
                raise RuntimeError("retrieval failed")
            return (time.perf_counter() - t0) * 1000

        wall_start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run_one, q) for q in workload]
            for fut in futures:
                try:
                    latencies.append(fut.result())
                except Exception:
                    errors += 1
        wall_seconds = max(1e-6, time.perf_counter() - wall_start)
        results[f"threads_{workers}"] = {
            "workers": workers,
            "total_requests": requests_per_level,
            "errors": errors,
            "wall_seconds": round(wall_seconds, 3),
            "qps": round((requests_per_level - errors) / wall_seconds, 2),
            "latency_ms": _percentiles(latencies),
        }
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Evidence RAG retrieval latency, cache and concurrency")
    parser.add_argument("--dataset", type=Path, default=ROOT / "evaluation" / "dataset.json")
    parser.add_argument("--sample-size", type=int, default=20)
    parser.add_argument("--requests-per-level", type=int, default=80)
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation" / "runs" / "perf_benchmark.json")
    args = parser.parse_args()

    dataset = load_dataset(args.dataset)
    collection = dataset.cases[0].collection_name
    queries = [case.query for case in dataset.cases[: args.sample_size]]
    service = get_rag_service()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "collection": collection,
        "embedding_model": service.settings.embedding_model,
        "embedding_device": service.settings.embedding_device,
        "serial_vs_parallel": _measure_serial_vs_parallel(service, collection, queries),
        "cache_benchmark": _measure_cache_speedup(service, collection, queries),
        "concurrency_benchmark": _measure_concurrency(
            service,
            collection,
            queries,
            worker_counts=[1, 4, 8],
            requests_per_level=args.requests_per_level,
        ),
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
