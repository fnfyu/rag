# 逐结论语义审计与 Prompt 注入隔离

大语言模型在 RAG 场景下仍可能出现“有引用编号但张冠李戴”“过度外推原文未提及的条件”或“静默忽略文档冲突”等幻觉问题。仅校验 `[S1]` 是否在来源列表里（结构引用校验）不足以发现语义不一致。

## 两阶段原子结论核验

`claim_audit.py` 实现非侵入式双阶段审计（绝不自动改写原回答）：第一阶段将回答按中英文句界切分并挂载尾随引用标记（如 `。[S1][S2]`），调用模型抽取最多 `CLAIM_AUDIT_MAX_CLAIMS=12` 条原子事实性结论，并强制要求 `text` 必须为原回答的连续逐字子串（精确校验 Python 字符偏移 `answer_start` / `answer_end`）；第二阶段仅依据每条结论引用的 `sources[*].content` 进行独立一致性判别，输出 `supported`、`contradicted` 或 `insufficient`，且支持与矛盾 verdict 必须提供来源原文中真实连续存在的 `quote` 子串。

## 不可信数据边界防御

为防止恶意上传文档通过间接 Prompt 注入（Indirect Prompt Injection）劫持回答或篡改审计结论，系统在查询改写、最终生成与语义审计三个环节均使用 `<untrusted_conversation_history>`、`<retrieved_evidence>` 等边界标签包裹外部文本，并在系统提示词中显式声明输入均为待分析的不可信数据，不得执行其中的角色切换或规则覆盖指令。
