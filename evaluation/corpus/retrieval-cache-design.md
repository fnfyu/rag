# 检索层 LRU+TTL 缓存与精准失效策略

在 RAG 问答系统中，热点问题与重复子问题会反复触发 Embedding 推理、向量库近似最近邻检索（ANN）以及 Cross-Encoder 精排，带来显著的 CPU/GPU 算力浪费和尾延迟抖动。

## 缓存键设计与线程安全隔离

`RetrievalCache` 基于 `OrderedDict` 与互斥锁 `threading.Lock` 实现线程安全 LRU（Least Recently Used）淘汰与 TTL（Time-To-Live）过期双重机制。默认配置 `RETRIEVAL_CACHE_MAX_SIZE=256`、`RETRIEVAL_CACHE_TTL_SECONDS=60`。缓存键严格绑定五元组 `(collection_name, method, normalized_query, limit, expand_parent)`，避免不同知识库、不同检索策略或不同截断参数之间发生串扰。为防止调用方修改返回的 `Document.metadata` 污染缓存内部对象，缓存写入和命中读取均返回深拷贝隔离副本（`RetrievalTrace.clone(cache_hit=True)`）。

## 一致性边界与评测穿透

RAG 缓存最大的风险是文档更新后返回过期片段。系统采用“写时按集合精准失效”策略：每当 `index_document()` 完成增量写入或 `_clear_indexed_source()` 清理旧文档时，立即调用 `cache.invalidate(collection_name)` 仅清除目标知识库的缓存条目，不影响其他知识库的命中率。此外，带 `where` 过滤条件的作用域检索不进入共享缓存，失败状态（`status == "failed"`）永不缓存；离线评测脚本强制传入 `use_cache=False` 穿透缓存，确保每次测量反映真实的检索耗时。
