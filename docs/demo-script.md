# 完整 Demo 录制与部署脚本

## 90 秒录制顺序

1. 打开工作台：展示健康状态、知识库会话和“证据驱动 · 可评测 · 可追溯”定位。
2. 上传 `evaluation/corpus/retrieval.md` 或一份真实项目资料：依次展示 `queued → parsing → chunking → embedding → persisting → ready`，强调没有虚假的处理中百分比。
3. 提问“RRF 如何融合向量和 BM25？”：展示流式回答、`[S1]` 可点击引用、文件定位和 excerpt。
4. 展开“检索轨迹”：展示并发双路向量/BM25 候选、RRF、Cross-Encoder 与阶段耗时；若未配置 reranker 权重，展示 `effective_method=rrf` 的诚实降级。
5. 触发引用审计与逐结论核验：展示结构引用校验（`valid/missing/invalid`）与原子结论原文 `quote` 匹配。
6. 打开“评测”：展示 **80 条**自建中文工程标注问题、dataset fingerprint、Vector/BM25/RRF/Rerank 的 Recall@K、MRR、nDCG@K、Avg/P95 延迟与逐题命中。
7. 最后打开 API `/health` 或 `/docs`：展示零副作用配置级健康检查、PostgreSQL 连接池状态、LRU+TTL 检索缓存命中率与 `X-Request-ID` / `X-Process-Time-Ms` 响应头。

## 部署前检查

### 容器化一键部署（推荐）
- 配置 `.env` 或 compose 环境变量（`APP_ENVIRONMENT=production`、`API_KEY`、`POSTGRES_PASSWORD`、`EMBEDDING_MODEL`、`OLLAMA_MODEL` 等）。
- 执行 `docker compose up -d --build`，PostgreSQL 16 将自动执行 `scripts/init_db.sql` 并通过健康检查后拉起后端，Nginx 反代 `/api/`（已关闭缓冲支持 SSE）。

### 手动部署检查
- 设置 `APP_ENVIRONMENT=production`、`API_KEY`、`DATABASE_URL`、`DB_POOL_MIN_CONN`/`DB_POOL_MAX_CONN`、`EMBEDDING_MODEL`、`OLLAMA_MODEL` 和 `CORS_ORIGINS`。
- 执行 `scripts/init_db.sql`，确认 PostgreSQL、Chroma 持久目录和 Ollama 可访问。
- 运行 benchmark 索引、80 题评测与性能压测命令，确保 `evaluation/runs/latest.json` 与 `evaluation/runs/perf_benchmark.json` 可被实例读取。
- 前端生产构建后由同源反向代理托管静态资源并转发 `/api` 到 FastAPI，避免把长期 `API_KEY` 暴露到浏览器 bundle。

当前仓库不包含云账号、域名或录屏凭据，因此不伪造“已上线/已录制”状态；按上述步骤即可在任意目标环境复现完整链路。
