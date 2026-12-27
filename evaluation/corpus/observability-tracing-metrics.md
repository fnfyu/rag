# 后端可观测性：日志、指标与链路追踪三支柱

AI 应用的端到端请求往往串联 API 网关、向量检索、词法检索、重排模型、多轮 LLM 规划与数据库落盘，缺少可观测性会让线上慢查询和偶发幻觉极难定位。

## 黄金信号与分位数统计

评估后端与 RAG 检索性能不能只看平均值（Average），因为模型冷启动、垃圾回收或长文本输入会拉高长尾延迟。工程上必须监控延迟分位数（P50、P95、P99）、吞吐量（QPS）、错误率与降级率（Fallback Rate）。Evidence RAG 在离线评测汇总中自动输出各策略的 `avg`、`p50`、`p95` 延迟，在在线响应头中输出 `X-Request-ID` 与 `X-Process-Time-Ms`，并将每阶段耗时（`vector`、`bm25`、`rrf`、`rerank`、`context`）结构化记录在 `RetrievalTrace` 中。

## 健康探针语义分离

容器编排（Docker / Kubernetes）应严格区分存活探针（Liveness Probe）与就绪探针（Readiness Probe）。本项目的 `/health` 端点遵循“零副作用”原则：只检查环境变量配置、连接池与资源加载状态，绝不在探针请求中触发本地 Embedding 模型加载或外部网络下载，避免冷启动阶段探针超时引发容器重启循环。
