# 结构感知索引与预算化原文上下文编排

固定字符数盲切（Fixed-size Chunking）常把 Markdown 表格的表头与数据行撕裂、截断代码块或破坏章节层级，导致检索召回的片段丢失主语与列含义。

## 结构解析与表头恢复

开启 `STRUCTURE_INDEXING_ENABLED=true` 后，`structure.py` 在切分前解析文档的标题层级路径（`section_path`）、段落、代码块与表格边界。对于跨块的长表格，子片段自动继承所属列头，避免模型面对孤立数字行产生误判；检索向量化文本可携带结构化上下文前缀，而展示与核验用的 `original_content` 保持与原文逐字一致，不破坏字符偏移定位。

## 预算化窗口合并与来源轮转

`context_composer.py` 在 `CONTEXT_TOKEN_BUDGET=6000` 和 `CONTEXT_MAX_DOCUMENTS=8` 的约束下组装最终证据上下文：同一父片段内邻近命中的多个子窗口（间隔不超过 `CONTEXT_NEIGHBOR_CHARS=240`）会合并为更连贯的局部区间，离散窗口之间使用显式分隔符标明不连续性；多来源文档按相关性与来源多样性轮转入选，避免单一长文档垄断整个上下文窗口。
