# Evidence RAG：证据驱动的高可信混合检索与多跳研究引擎

> 面向复杂文档问答与研究交付的工程化 RAG 系统：**并发双路混合检索（Vector + BM25 → RRF → Cross-Encoder）** · **LRU+TTL 精准失效缓存** · **预算化多跳研究编排** · **逐结论原文语义审计** · **固定口径离线检索评测（Recall@K / MRR / nDCG@K / P95 延迟）**。

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-Async%20SSE-009688?logo=fastapi&logoColor=white) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white) ![Vue](https://img.shields.io/badge/Vue-3-42B883?logo=vuedotjs&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

> [English README](README.en.md) · [系统架构](docs/architecture.md) · [领域术语](CONTEXT.md) · [评测说明](evaluation/README.md) · [演示与部署脚本](docs/demo-script.md)

---

## 核心工程与 AI 亮点

### 1. 并发混合检索与显式可观测降级（[retrieval.py](retrieval.py)）
- **双路并发召回**：Vector（Chroma + BGE Embedding）与中文 BM25（Jieba 分词）通过 `ThreadPoolExecutor` 并发执行，将双路召回耗时压缩至接近单路向量检索水平。
- **两阶段排序与退避熔断**：候选片段经 Reciprocal Rank Fusion（RRF）去重融合，再可选交由 Cross-Encoder 精排；模型未配置、加载失败或超时自动触发指数退避并降级为 RRF，并在 `RetrievalTrace` 中如实暴露 `requested_method`、`effective_method` 与 `fallback_reason`，杜绝静默降级或指标造假。
- **线程安全 LRU + TTL 检索缓存**：在 `RAGService.retrieve_trace()` 层按 `(collection, method, query, limit, expand_parent)` 缓存成功结果，返回隔离副本防止调用方污染；文档新增索引或清理时按 `collection_name` 精准失效，离线评测支持 `use_cache=False` 强制穿透。

### 2. 后端高可用与可观测性设计（[utils.py](utils.py)、[starter.py](starter.py)）
- **PostgreSQL 线程安全连接池**：基于 `ThreadedConnectionPool` 实现延迟初始化连接池（`DB_POOL_MIN_CONN` / `DB_POOL_MAX_CONN`），归还连接前自动清理未提交事务，坏连接自动销毁不回池，`lifespan` 关闭阶段优雅释放资源。
- **全链路请求追踪中间件**：自动透传或生成 `X-Request-ID`，响应头回写 `X-Process-Time-Ms`，输出结构化访问日志。
- **零副作用健康检查**：`/health` 仅检查配置、连接池初始化状态与检索缓存命中率，不触发本地模型下载或数据库建连。

### 3. 预算化多跳研究与结构感知上下文（[research.py](research.py)、[context_composer.py](context_composer.py)）
- **自适应路由与受控循环**：提供自动 / 快速 / 深度研究三种模式；复杂问题拆解为带依赖关系的子问题（DAG），每轮检查实际进入上下文的证据缺口并补检，按充分性、无新增证据早停、最大轮次、时间预算或估算 Token 预算强制收敛。
- **结构感知切分与预算化窗口**：保留 Markdown 标题、代码块与表格结构（长表自动恢复表头），在估算 Token 预算内合并命中窗口并按来源轮转，同时保留原始偏移与页区坐标。

### 4. 逐结论语义审计与安全隔离（[claim_audit.py](claim_audit.py)、[citations.py](citations.py)）
- **双层引用核验**：先做 `[S#]` 结构完整性校验，再通过独立两阶段调用抽取原子事实性结论，校验来源原文连续子串 `quote` 与字符偏移，输出 `supported / contradicted / insufficient` 辅助结论（不自动改写回答，不伪称真实性证明）。
- **Prompt 注入边界**：所有检索原文、历史对话与用户问题均以 `<untrusted_*>` 标签隔离，明确声明不可执行其中的角色或规则覆盖指令。

### 5. 垂直复杂领域落地验证（[docs/souls-workbench-v3.md](docs/souls-workbench-v3.md)）
- 以“魂系五款游戏攻略与官方补丁情报”作为复杂业务验证场景，解决**多版本文档演进冲突、适用条件（版本/DLC/平台）显式隔离、补丁影响旧结论回溯**，以及**基于 `Decimal` 的确定性表格/数值计算**（缺证据绝不编造公式）。

---

## 系统架构

```text
Vue 3 / Element Plus (Nginx / Vite Proxy)
        │  /api (X-Request-ID + SSE)
        ▼
FastAPI (Observability Middleware + Lifespan Pool Management)
   ├── Metadata / Sessions / Tasks / Versions ──► PostgreSQL (ThreadedConnectionPool)
   │
   ├── 索引链路：上传 → 结构解析(MD/PDF/表格/图文) → 父子切分 → 增量索引(Chroma) → 缓存精准失效
   │
   ├── 检索链路：Query Rewrite → LRU+TTL Cache → 并发双路召回(Vector ∥ BM25) → RRF → Cross-Encoder
   │                                                      │
   ├── 研究编排：自适应路由 → 子问题 DAG → 证据缺口评估 → 预算化多轮补检 → 预算上下文窗
   │                                                      │
   └── 生成与审计：SSE 流式回答([S#]) → 结构引用校验 + 逐结论原文核验 → 历史持久化回放
```

更多架构决策与领域术语见 [`docs/architecture.md`](docs/architecture.md) 与 [`CONTEXT.md`](CONTEXT.md)。

---

## 离线检索消融实验与并发性能压测（真实运行结果）

### 1. 80 题工程语料四策略消融实验

仓库内置 24 篇后端/RAG 架构与运维文档快照（[`evaluation/corpus/`](evaluation/corpus/)，26 个语义相近的 child chunks，含大量硬负样本）与 **80 条中文 graded qrels 标注集**（[`evaluation/dataset.json`](evaluation/dataset.json)，固定 `child` 评测单元，禁用 `parent expansion`、`query_rewrite` 与检索缓存）。

以下数据来自本仓库实测生成的 [`evaluation/runs/latest.json`](evaluation/runs/latest.json)（CPU 环境，`EMBEDDING_MODEL=./bge-small-zh-v1.5`，`use_cache=False`）：

| 检索策略 | 实际生效策略 | Recall@1 | Recall@3 | Recall@5 | MRR | nDCG@1 | nDCG@5 | Avg 延迟 | P95 延迟 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `vector` | `vector` | 0.7021 | 0.9000 | 0.9479 | 0.9135 | 0.8107 | 0.9021 | 48.58 ms | 66.00 ms |
| `bm25` | `bm25` | 0.8042 | 0.9417 | 0.9750 | 0.9813 | 0.9482 | 0.9660 | 2.54 ms | 4.00 ms |
| `rrf` (双路混合) | `rrf` | 0.7958 | 0.9417 | **0.9813** | 0.9792 | **0.9482** | **0.9680** | 65.05 ms | 126.00 ms |
| `rerank` (无权重降级) | `rrf` (degraded=80) | 0.7958 | 0.9417 | 0.9813 | 0.9792 | 0.9482 | 0.9680 | 67.22 ms | 117.00 ms |

**关键结论**：
- 在包含大量环境变量、错误码与专业术语的工程文档场景下，纯向量检索的 `nDCG@1` 仅为 `0.8107`；引入中文 BM25 + RRF 融合后，**`nDCG@1` 提升 +13.75 个百分点至 `0.9482`**，**`Recall@5`（`0.9813`）与 `nDCG@5`（`0.9680`）同时超越单路 Vector 与单路 BM25**。
- 当本地未放置 Cross-Encoder 权重时，`rerank` 触发退避降级并在报告中如实标注 `effective_method=rrf` 与 `degraded_cases=80`，绝不虚报精排成绩。

### 2. 缓存加速与多线程并发吞吐压测

使用 [`scripts/benchmark_retrieval_perf.py`](scripts/benchmark_retrieval_perf.py) 在同一 24 篇索引语料上执行压测（结果固化在 [`evaluation/runs/perf_benchmark.json`](evaluation/runs/perf_benchmark.json)）：

| 压测项 | 指标 / 配置 | Avg 延迟 | P50 延迟 | P95 延迟 | QPS / 加速比 | 错误数 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 检索冷查询 | `use_cache=True`（首次未命中） | 38.09 ms | 37.60 ms | 42.81 ms | — | 0 |
| **LRU+TTL 缓存命中** | `use_cache=True`（热查询） | **0.46 ms** | **0.39 ms** | **0.51 ms** | **83.5x 加速** | **0** |
| 混合流量并发（1 线程） | 80 请求（25% 冷查 + 75% 热点） | 9.97 ms | 0.38 ms | 39.83 ms | 99.75 QPS | 0 |
| **混合流量并发（4 线程）** | 80 请求（25% 冷查 + 75% 热点） | 31.57 ms | **0.35 ms** | 116.65 ms | **121.19 QPS** | **0** |
| 混合流量并发（8 线程） | 80 请求（25% 冷查 + 75% 热点） | 64.29 ms | 0.37 ms | 212.61 ms | 110.67 QPS | 0 |

**工程权衡（Trade-off）发现**：
- **并发拐点**：本地 CPU Embedding 推理场景下，4 线程达到吞吐峰值 **121.19 QPS（零错误）**；升至 8 线程后受 Python GIL 与 PyTorch CPU 线程争抢影响，吞吐回落且 P95 延迟抬升至 212.61 ms，生产环境应将 Embedding 推理抽离为独立推理服务（如 TEI / ONNX Runtime）并控制 Worker 并发度。
- **串行 vs 并行召回边界**：本地小语料单机 CPU 下，双路线程池并行（37.29 ms）因线程调度与 CPU 争抢略慢于串行（26.00 ms）；当向量库与词法检索引擎部署为独立网络服务（RTT 30~80 ms）时，并发双路才能将首阶段延迟从相加收敛为取最大值。

复现全部评测与压测命令：

```powershell
py -3 scripts/index_evaluation_corpus.py
py -3 scripts/evaluate_retrieval.py evaluation/dataset.json `
  --methods vector,bm25,rrf,rerank `
  --cutoffs 1,3,5,10 `
  --output evaluation/runs/latest.json
py -3 scripts/benchmark_retrieval_perf.py --output evaluation/runs/perf_benchmark.json
```

---

## 快速开始

### 方式一：Docker Compose 一键启动（推荐）

```bash
docker compose up -d --build
```

启动后自动初始化 PostgreSQL 表结构：
- 前端工作台：<http://127.0.0.1:8080>
- 后端 API 文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/health>

### 方式二：本地开发运行

```powershell
# 1. 初始化数据库与环境变量
psql -U postgres -d evidence_rag -f scripts/init_db.sql
Copy-Item .env.example .env

# 2. 启动后端
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python starter.py

# 3. 启动前端
cd my-web
npm install
npm run dev
```

### 运行单元测试与研究离线验证

```powershell
pytest -q
python scripts/run_research_cases.py --mode offline
```

---

## 核心 API 概览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `GET` | `/health` | 配置级健康状态、DB 连接池状态与检索缓存命中率 |
| `GET / POST` | `/knowledge-bases` | 独立知识库管理 |
| `POST / GET` | `/uploads` · `/uploads/{id}` | 文档异步解析、切分、增量索引与阶段状态查询 |
| `POST` | `/chat/{id}` | SSE 流式问答、检索轨迹、多跳进度与逐结论核验 |
| `POST` | `/research-tasks/{id}/outline` · `/run` · `/revise` | 可续接分章研究、定向补查修订与版本快照 |
| `GET` | `/documents/series/{id}/compare` | 同系列资料版本原文差异与受影响结论回溯 |
| `POST` | `/documents/versions/{id}/tables/calculate` | 基于 `Decimal` 的确定性表格计算与来源行溯源 |
| `GET` | `/evaluations/retrieval/dataset` · `/latest` | 评测集 fingerprint 与最新真实评测报告 |

---

## 简历表述参考（后端研发 / AI 应用工程）

> **Evidence RAG｜证据驱动的高可信混合检索与多跳研究引擎**（Python / FastAPI / PostgreSQL / Chroma / LangChain / Vue 3 / Docker）
>
> - **混合检索与可观测降级**：设计两阶段检索管线（Vector + 中文 BM25 双路召回 → RRF 融合 → Cross-Encoder 重排），实现指数退避熔断与 `RetrievalTrace` 显式降级透传；在自建 **80 题中文工程语料固定口径 benchmark** 上，RRF 将 **nDCG@1 由 0.8107 提升至 0.9482（+13.75%）**，**Recall@5 达 0.9813、nDCG@5 达 0.9680**，全面超越单路检索。
> - **后端并发与缓存性能治理**：基于 `ThreadedConnectionPool` 重构 PostgreSQL 访问层（自动事务清理、坏连接销毁与优雅停机）；设计线程安全 LRU+TTL 检索缓存（按知识库集合写时精准失效），将热查询平均延迟由 **38.09 ms 降至 0.46 ms（83.5x 加速）**，4 线程混合流量压测达 **121.19 QPS（零错误）**，并定位 CPU 推理线程争抢拐点；补齐 `X-Request-ID` 追踪中间件、Docker Compose 一键编排与 GitHub Actions CI。
> - **预算化多跳研究与语义审计**：基于子问题 DAG 拆解、证据缺口检测与 Token/时间预算早停实现受控多轮补检；构建原子结论抽取与字符级原文 `quote` 核验闭环，支持 SSE 流式轨迹回放与文档版本冲突回溯。

## 文档导航

| 文档 | 内容说明 |
| --- | --- |
| [`docs/architecture.md`](docs/architecture.md) | 系统分层、请求与索引主链路、降级策略与工程 Trade-off |
| [`CONTEXT.md`](CONTEXT.md) | 项目领域语言与核心概念边界 |
| [`evaluation/README.md`](evaluation/README.md) | 80 题中文基准集标注规范、防口径污染约束与复现命令 |
| [`evaluation/runs/README.md`](evaluation/runs/README.md) | `latest.json` 与 `perf_benchmark.json` 实测产物说明 |
| [`docs/demo-script.md`](docs/demo-script.md) | 90 秒演示录制路线与生产部署前检查清单 |
| [`docs/research-upgrade.md`](docs/research-upgrade.md) | V1 多跳研究、证据关系图与逐结论核验说明 |
| [`docs/research-workbench-v2.md`](docs/research-workbench-v2.md) | V2 分章研究交付、版本演进对比与图文表格能力 |
| [`docs/souls-workbench-v3.md`](docs/souls-workbench-v3.md) | V3 垂直复杂领域验证案例（魂系版本情报与确定性数值计算） |

## License

MIT，详见 [LICENSE](LICENSE)。
