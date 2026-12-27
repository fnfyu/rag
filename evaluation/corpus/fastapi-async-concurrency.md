# FastAPI 异步事件循环与阻塞任务隔离

FastAPI 基于 Starlette 与 `asyncio` 事件循环，适合高并发 I/O 密集型网关与 SSE 流式响应。但在 AI 应用后端中，Embedding 编码、Cross-Encoder 推理、BM25 分词、`psycopg2` 同步数据库查询与 PDF 解析均属于 CPU 密集或同步阻塞操作。

## 阻塞事件循环的危害与隔离手段

若直接在 `async def` 路由协程中调用同步阻塞函数，会卡死整个事件循环，导致 `/health` 探针超时、SSE 心跳断连及并发请求排队。正确做法包括：将查询改写、混合检索等同步调用卸载到受控 `ThreadPoolExecutor`（如 `QUERY_REWRITE_EXECUTOR` 与 `hybrid-recall` 线程池），通过 `asyncio.to_thread()` 或 `loop.run_in_executor()` 桥接协程；对外部模型调用统一包裹 `asyncio.timeout()`（如 `GENERATION_TIMEOUT_SECONDS=120`、`QUERY_REWRITE_TIMEOUT_SECONDS=8`），防止下游 Ollama 卡死拖垮连接资源。

## 请求链路追踪与中间件开销控制

HTTP 可观测中间件为每个请求提取或生成 `X-Request-ID`，通过 `time.perf_counter()` 记录毫秒级耗时并回写 `X-Process-Time-Ms` 响应头。对于 SSE 流式接口（`StreamingResponse`），中间件统计的是响应头返回前的首包准备耗时，而完整流式生成与审计耗时则通过 SSE 事件内的结构化 trace 字段持久化到 PostgreSQL。
