# Evidence RAG 标注问题集与性能基准

这里是项目自建的、可版本化的中文工程能力 benchmark，而不是从公开数据集复制的样例。

- `dataset.json`（`evidence-rag-engineering-zh-v2`）：**80 条**带分级相关度（graded qrels）的中文问题，覆盖 exact keyword（环境变量/错误码）、口语化语义改写、并发混合检索、降级熔断、连接池、缓存一致性、多跳研究、逐结论语义审计、MVCC、HNSW、Docker/CI 与跨文档多跳关联。
- `corpus/`：**24 篇**中文后端与 RAG 架构/运维资料（含大量语义相近的 hard negatives），在固定 `legacy_recursive` 切分配置下产生 **26 个** child evidence；索引 CLI 显式关闭结构切分以保持 qrels 口径稳定。
- `corpus-manifest.json`：运行索引脚本后生成，记录每个语料文件的 `SHA-256` 哈希、切分参数以及完整的 `chunk_ids` 列表。
- `runs/latest.json`：运行评测 CLI 后生成的真实消融报告（含 Recall@K、MRR、nDCG@K、降级统计与 `latency_ms` 的 `avg`/`p50`/`p95`）。
- `runs/perf_benchmark.json`：运行并发与缓存压测脚本生成的真实性能基准报告。

## 标注与防口径污染约定

- 判定单元固定为 child evidence ID（`source_id:parent_index:child_index`），禁用 `parent expansion`、`query_rewrite` 且评测强制传入 `use_cache=False` 穿透检索缓存。
- `relevance` 数组只列出**已判定为相关**的片段，等级 1–3；未列出的 child evidence 视为等级 0（不相关），`qrels_exhaustive: true` 表示当前全部 26 个 child evidence 均已完成人工相关性判断。
- 改变切分配置或增删语料会改变 evidence ID 与 `snapshot_id`，必须重新生成 `corpus-manifest.json` 并同步提升数据集版本。
- 报告汇总中 `summary.<strategy>.effective_method` / `degraded_cases` / `failed_cases` 与 `run.effective_strategies` 记录每个策略**实际**执行的排序路径：`rerank` 未配置或权重缺失时该值为 `rrf`，严禁将 RRF 成绩冒充为 Cross-Encoder 成绩。

## 可复现运行

```powershell
# 1. 索引 24 篇语料并生成 corpus-manifest.json（需配置 EMBEDDING_MODEL）
py -3 scripts/index_evaluation_corpus.py

# 2. 运行 80 题四策略检索消融实验（只调用检索，不调用 Ollama）
py -3 scripts/evaluate_retrieval.py evaluation/dataset.json `
  --methods vector,bm25,rrf,rerank `
  --cutoffs 1,3,5,10 `
  --output evaluation/runs/latest.json

# 3. 运行串行/并行召回、LRU+TTL 缓存加速与多线程 QPS 压测
py -3 scripts/benchmark_retrieval_perf.py --output evaluation/runs/perf_benchmark.json
```

## 独立研究能力案例

[research/cases.json](research/cases.json) 与 [research/corpus/](research/corpus/) 覆盖跨文档比较、依赖多跳、表格操作、版本冲突与资料不足，独立于 80 题检索排序基准集。

```powershell
.\.venv\Scripts\python.exe scripts/run_research_cases.py --mode offline
.\.venv\Scripts\python.exe scripts/run_research_cases.py --mode live --case dependency-multihop
```

离线模式运行真实结构解析、BM25、图遍历、上下文编排和 quote 锚定，但规划和 judge 使用脚本化 fixture（`is_model_quality_benchmark=false`），仅用于验证端到端功能接线与早停收敛，不代表真实模型回答质量。
