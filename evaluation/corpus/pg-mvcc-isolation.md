# PostgreSQL MVCC 机制与事务隔离级别

PostgreSQL 通过多版本并发控制（MVCC）实现“读不阻塞写、写不阻塞读”，是高并发业务元数据存储（会话、文档版本、研究任务快照）的核心底座。

## 隔离级别与异常现象边界

PostgreSQL 默认隔离级别为 `READ COMMITTED`（读已提交），每条 SQL 语句看到语句开始前已提交的数据快照，避免脏读，但同一事务内两次查询可能出现不可重复读与幻读。对于报告版本号递增、文档同系列版本并发写入等强一致场景，可使用 `REPEATABLE READ`（基于事务开始快照）配合唯一约束或行级锁（`SELECT ... FOR UPDATE`）；若需要完全消除写偏斜（Write Skew），则需启用 `SERIALIZABLE`（SSI 可串行化快照隔离）并在应用层对 `40001` 序列化失败错误实施有限次重试。

## 死元组与 Autovacuum 调优

MVCC 的 `UPDATE` 和 `DELETE` 不会原地覆盖旧行，而是标记旧版本元组为死元组（dead tuples）并写入新版本。若高频更新 `upload_jobs` 或 `research_tasks` 状态表且存在长事务阻塞清理，表膨胀（Table Bloat）会导致全表扫描和索引性能急剧下降。因此必须避免长事务持有连接，并针对高频更新表调低 `autovacuum_vacuum_scale_factor` 及时回收空间。
