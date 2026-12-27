# Evidence RAG: Evidence-Driven Hybrid RAG & Multi-Hop Research Engine

> [中文文档](README.md) · [Architecture](docs/architecture.md) · [Domain Context](CONTEXT.md) · [Evaluation Guide](evaluation/README.md)

Evidence RAG is an engineering-focused Retrieval-Augmented Generation platform built with **FastAPI**, **PostgreSQL**, **Chroma**, **LangChain**, **Vue 3**, and **Docker**. It pairs concurrent hybrid retrieval (`Vector + BM25 → RRF → Cross-Encoder`) with explicit degradation traces, thread-safe LRU+TTL caching, PostgreSQL connection pooling, budgeted multi-hop research orchestration, per-claim semantic auditing, and reproducible offline ranking/performance benchmarks.

## Engineering & AI Highlights

- **Concurrent Hybrid Retrieval & Explicit Degradation** (`retrieval.py`): Vector and Chinese BM25 recall run concurrently via `ThreadPoolExecutor`, fuse through Reciprocal Rank Fusion (`RRF_K=60`), and optionally rerank with a Cross-Encoder guarded by lock timeout and exponential backoff. `RetrievalTrace` exposes `requested_method`, `effective_method`, and `fallback_reason` so degraded RRF runs are never misreported as Cross-Encoder results.
- **LRU+TTL Retrieval Cache with Targeted Invalidation** (`retrieval.py`, `backend.py`): Thread-safe `RetrievalCache` keyed by `(collection, method, query, limit, expand_parent)` returns isolated deep copies, invalidates per collection on indexing/deletion, and supports `use_cache=False` for offline benchmarks.
- **PostgreSQL Connection Pool & Observability** (`utils.py`, `starter.py`): Lazy `ThreadedConnectionPool` with automatic transaction rollback, broken-connection eviction, and graceful shutdown in FastAPI `lifespan`. HTTP observability middleware injects/propagates `X-Request-ID`, returns `X-Process-Time-Ms`, and logs structured request timings. `/health` inspects configuration, pool state, and cache hit rate with zero model/DB side effects.
- **Budgeted Multi-Hop Research & Claim Auditing** (`research.py`, `claim_audit.py`, `context_composer.py`): Complex questions decompose into dependency-aware subquestions bounded by round, time, and estimated token budgets with no-new-evidence early stopping. Two-stage claim auditing extracts atomic factual spans and verifies literal source `quote` substrings under `<untrusted_*>` prompt-injection boundaries.
- **Containerization & CI**: Multi-stage Vue/Nginx and FastAPI `Dockerfile`s, one-command `docker-compose.yml` (with PostgreSQL schema bootstrap), GitHub Actions CI (`py_compile`, `pytest`, frontend production build), and unit tests covering retrieval, caching, research budgets, claim audit, DB pool, and middleware.

## Offline Retrieval & Performance Benchmarks (Real Runs)

### 1. 80-Query Chinese Engineering Benchmark (`evaluation/runs/latest.json`)

Evaluated on 24 engineering/RAG documents (26 child chunks with hard negatives) and 80 graded Chinese queries (`judgment_unit=child`, `EMBEDDING_MODEL=./bge-small-zh-v1.5`, CPU, `use_cache=False`):

| Strategy | Effective Method | Recall@1 | Recall@5 | MRR | nDCG@1 | nDCG@5 | Avg Latency | P95 Latency |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `vector` | `vector` | 0.7021 | 0.9479 | 0.9135 | 0.8107 | 0.9021 | 48.58 ms | 66.00 ms |
| `bm25` | `bm25` | 0.8042 | 0.9750 | 0.9813 | 0.9482 | 0.9660 | 2.54 ms | 4.00 ms |
| `rrf` (Hybrid) | `rrf` | 0.7958 | **0.9813** | 0.9792 | **0.9482** | **0.9680** | 65.05 ms | 126.00 ms |
| `rerank` (no weights fallback) | `rrf` (degraded=80) | 0.7958 | 0.9813 | 0.9792 | 0.9482 | 0.9680 | 67.22 ms | 117.00 ms |

### 2. Cache & Concurrency Benchmark (`evaluation/runs/perf_benchmark.json`)

- **LRU+TTL Cache Hit**: reduces average retrieval latency from **38.09 ms → 0.46 ms (83.5x speedup, P95 0.51 ms)**.
- **Mixed Traffic Concurrency (80 requests, 25% cold / 75% hot)**: peaks at **121.19 QPS (0 errors)** at 4 worker threads, while 8 threads reveal the CPU PyTorch/GIL contention inflection point (110.67 QPS, P95 212.61 ms).

## Quick Start

### Docker Compose

```bash
docker compose up -d --build
```

- UI: <http://127.0.0.1:8080>
- API Docs: <http://127.0.0.1:8000/docs>
- Health: <http://127.0.0.1:8000/health>

### Local Development & Benchmarks

```powershell
psql -U postgres -d evidence_rag -f scripts/init_db.sql
Copy-Item .env.example .env
pip install -r requirements.txt
python starter.py

# Run tests and benchmarks
pytest -q
py -3 scripts/index_evaluation_corpus.py
py -3 scripts/evaluate_retrieval.py evaluation/dataset.json --methods vector,bm25,rrf,rerank --cutoffs 1,3,5,10 --output evaluation/runs/latest.json
py -3 scripts/benchmark_retrieval_perf.py --output evaluation/runs/perf_benchmark.json
```

## License

MIT, see [LICENSE](LICENSE).
