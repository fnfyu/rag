# Cross-Encoder 二阶段精排与退避熔断

双塔向量模型（Bi-Encoder）将查询与文档分别编码，无法在 Token 级别进行深度交互注意力计算；Cross-Encoder 将 `(query, passage)` 拼接输入同一 Transformer 编码器，交互精度显著更高，但推理计算量随候选集规模线性增长，因此只适合作为二阶段精排（对 Top-20 候选重排取 Top-6）。

## 锁超时与指数退避降级

在 CPU 或有限 GPU 环境下，Cross-Encoder 推理易成为并发瓶颈。`CrossEncoderReranker` 使用 `RLock.acquire(timeout=RERANKER_TIMEOUT_SECONDS)` 保护模型加载与推理，超时立即放弃精排并返回 `fallback_reason="reranker_lock_timeout"`。当遇到模型缺失、加载异常（`OSError`、`ImportError`）或非有限分数（`NaN`/`Inf`）时，熔断器记录失败次数并计算指数退避时间窗（永久性加载故障基准 300 秒，瞬时推理异常基准 15 秒，上限 900 秒），退避期内直接快速降级回 RRF 排序，避免雪崩式重复报错。

## 指标诚实性契约

降级后 `RerankOutcome` 与 `RetrievalTrace` 明确标出 `requested_method="rerank"`、`effective_method="rrf"` 及 `degraded_cases` 计数。无论是前端引用抽屉还是离线评测 JSON 报告，都禁止将降级后的 RRF 结果伪装成 Cross-Encoder 精排成绩。
