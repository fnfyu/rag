# 并发双路召回与 RRF 融合工程实践

单路向量检索擅长语义近义表达，但对精确错误码、配置环境变量（如 `RERANKER_TIMEOUT_SECONDS`）和专有名词敏感度不足；单路 BM25 词法检索对字面精确匹配极强且耗时极低，但难以跨越同义改写。因此工业级 RAG 普遍采用两路混合召回加倒数排名融合（Reciprocal Rank Fusion, RRF）。

## 串行瓶颈与线程池并发化

传统串行实现先等待向量检索返回，再执行 BM25 词法召回，总首阶段耗时为两者之和。Evidence RAG 在 `HybridRetriever` 中引入共享 `ThreadPoolExecutor`（配置项 `RETRIEVAL_PARALLEL_WORKERS`，默认 4），在 `rrf` 与 `rerank` 模式下并行提交 `vector` 与 `bm25` 两个召回任务，使首阶段耗时从 `T_vector + T_bm25` 压缩至 `max(T_vector, T_bm25)`。实测中 BM25 耗时仅数毫秒，并发后混合检索平均延迟几乎与单路向量检索持平。

## RRF 权重公式与确定性排序

RRF 按公式 `score(d) = sum(1 / (rrf_k + rank_i(d)))` 计算融合得分，其中默认平滑常数 `RRF_K=60`，能够有效抑制单一路径极端靠前但另一路径未命中的噪声片段，同时无需对余弦相似度与 BM25 无界得分做脆弱的线性归一化。当两条路径得分相同时，系统按稳定的 `chunk_id` 字典序打破并列，确保离线回归测试与线上排障结果完全可复现。
