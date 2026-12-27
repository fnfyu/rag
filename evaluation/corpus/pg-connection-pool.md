# PostgreSQL 连接池与事务生命周期治理

在高并发 FastAPI 后端服务中，为每个 HTTP 请求临时建立和关闭 PostgreSQL 连接会触发频繁的 TCP 三次握手、TLS 协商以及数据库后端进程（backend process）派生开销，导致连接数迅速打满 `max_connections` 并引发 `FATAL: sorry, too many clients already`。

## 线程安全连接池选型与参数边界

Evidence RAG 在同步 PostgreSQL 驱动 `psycopg2` 之上采用 `ThreadedConnectionPool` 实现延迟初始化连接池。关键配置项包括 `DB_POOL_MIN_CONN`（默认 1，维持最小热连接）与 `DB_POOL_MAX_CONN`（默认 10，限制单进程最大连接上限）。多 Worker 部署（如 Gunicorn/Uvicorn `--workers 4`）时，总连接数上限为 `workers * DB_POOL_MAX_CONN`，必须低于数据库实例 `max_connections` 并预留运维连接余量。

## 异常回滚与坏连接隔离

连接归还连接池前存在两类经典隐患：一是业务异常或只读查询未显式结束事务，导致连接处于 `idle in transaction` 状态，长期阻塞 `VACUUM` 清理死元组；二是网络闪断或数据库重启造成连接已失效（`connection.closed != 0`）。因此连接上下文管理器必须在异常路径执行 `rollback()`，在 `finally` 阶段检查 `connection.status != STATUS_READY` 并清理残留事务；一旦检测到连接已关闭或回滚失败，必须调用 `pool.putconn(conn, close=True)` 销毁坏连接，防止污染后续请求。应用关闭时在 FastAPI `lifespan` 的 `finally` 阶段调用 `close_db_pool()` 优雅释放所有池内连接。
