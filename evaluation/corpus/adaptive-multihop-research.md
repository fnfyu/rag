# 预算化多跳研究编排与证据缺口早停

单轮检索对于“单一事实查询”足够高效，但面对跨文档对比、依赖链路追踪或版本冲突分析时，单次查询往往遗漏中间实体。Evidence RAG 的 `ResearchEngine` 采用可解释路由与受控多跳循环平衡质量与成本。

## 子问题 DAG 拆解与预算边界

当问题命中对比、权衡、依赖、冲突等复杂特征词（或用户显式选择深度研究模式）时，规划器将主问题拆解为最多 `RESEARCH_MAX_TASKS`（默认 4）个子问题，并维护 `depends_on` 有向无环图（DAG）依赖关系。所有规划与缺口评估调用均受四重硬预算约束：最大轮次 `RESEARCH_MAX_ROUNDS=3`、总时间预算 `RESEARCH_TIME_BUDGET_SECONDS=90`、规划估算 Token 预算 `RESEARCH_PLANNING_TOKEN_BUDGET=16000` 以及单次模型超时 `RESEARCH_MODEL_TIMEOUT_SECONDS=25`。

## 证据缺口评估与早停收敛

每轮检索后，系统基于“实际选入预算上下文窗口的片段”而非全部候选集评估每个子问题是否存在证据缺口。若所有子问题证据充分，则以 `sufficient_evidence` 提前收敛；若新一轮补检未引入任何新的唯一 `evidence_key`，则触发无新增证据早停，防止模型陷入无效循环。完整计划、轮次、停止原因与估算 Token 消耗通过 SSE 实时推送给前端。
