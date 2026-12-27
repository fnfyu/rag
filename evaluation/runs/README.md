# 评测与压测运行产物

本目录保存基于当前语料快照（`evaluation/corpus-manifest.json`）真实运行生成的 JSON 产物：

- `latest.json`：由 `scripts/evaluate_retrieval.py` 生成的 **80 题四策略检索消融报告**，包含数据集 fingerprint、各策略 Recall@K / MRR / graded nDCG@K、延迟分位数（`avg` / `p50` / `p95`）、逐题命中片段与真实降级 trace。
- `perf_benchmark.json`：由 `scripts/benchmark_retrieval_perf.py` 生成的 **串行/并行召回、LRU+TTL 缓存加速比与多线程（1/4/8）QPS 压测报告**。

仓库严禁提交未在当前索引快照上真实运行的虚构百分比；当 `latest.json` 不存在时，API 与前端明确返回 `not_run`（“暂无真实评测结果”）。
