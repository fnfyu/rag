# 容器化多阶段构建与 CI 质量门禁

个人或团队 AI 项目从本地脚本走向可交付工程，核心在于消除“在我机器上能跑”的环境差异，并通过自动化流水线守住回归底线。

## 多阶段构建与反代解耦

前端 Vue 3 应用采用 Docker 多阶段构建：第一阶段在 `node:20-alpine` 中执行 `npm ci && npm run build` 产出静态资源，第二阶段仅将 `dist/` 复制到轻量 `nginx:1.27-alpine` 镜像，镜像体积缩小 80% 以上。Nginx 承担 `/api/` 反向代理至后端 FastAPI，并显式设置 `proxy_buffering off` 与 `proxy_read_timeout 300s`，防止缓冲导致 SSE 流式输出卡顿或长研究请求被提前切断。

## 一键编排与自动化 CI

`docker-compose.yml` 编排 PostgreSQL 16（挂载 `scripts/init_db.sql` 自动初始化表结构与 `pg_isready` 健康检查）、FastAPI 后端与 Nginx 前端，并支持本地模型目录只读挂载（`:ro`）。GitHub Actions CI 在每次 Push 与 Pull Request 时并行执行后端语法检查、`pytest` 单元测试套件与前端生产构建，确保核心检索逻辑、降级契约与前端构建持续处于可发布状态。
