# 证明审查的四组对照

运行提交 `f449da7`，模型 `deepseek-flash`，思考模式 `enabled`，输出上限 4,096 token，种子 42。
每组独立审查同样的 12 对稿件。每份稿件只请求一次，不使用工具。四组只改变指导语，没有加载完整技能包。

| 条件 | 全对 | 两稿均全对 | 答错 | 截断 | 格式异常 | 输入 token | 输出 token | 总 token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 17/24 | 6/12 | 4 | 3 | 0 | 8,229 | 30,844 | 39,073 |
| constraints | 19/24 | 8/12 | 4 | 1 | 0 | 8,589 | 31,946 | 40,535 |
| adaptive | 19/24 | 8/12 | 5 | 0 | 0 | 9,309 | 27,141 | 36,450 |
| procedural | 18/24 | 7/12 | 5 | 1 | 0 | 9,285 | 27,338 | 36,623 |

## 分项表现

前三列分别检查首错位置、理由类别和独立核算。误收与误拒按首错位置是否为零判定，只计可解析的回答。

| 条件 | 位置 | 理由 | 核算 | 误收错误稿 | 误拒正确稿 |
|---|---:|---:|---:|---:|---:|
| baseline | 19/24 | 17/24 | 20/24 | 0/11 | 2/10 |
| constraints | 20/24 | 19/24 | 21/24 | 0/12 | 2/11 |
| adaptive | 21/24 | 20/24 | 22/24 | 0/12 | 2/12 |
| procedural | 21/24 | 18/24 | 21/24 | 0/12 | 1/11 |

## 逐题核对

固定流程相对自适应新增 0 道全对，退步 1 道。全对要求三个字段同时正确。下表仅列出不一致的字段或未交付的原因。

| 题号 | baseline | constraints | adaptive | procedural |
|---|---|---|---|---|
| lean-conclusion-a | pass | pass | pass | pass |
| lean-conclusion-b | pass | pass | pass | pass |
| lean-premise-a | pass | pass | pass | pass |
| lean-premise-b | reason | pass | reason | reason |
| lists-cover-a | pass | pass | pass | pass |
| lists-cover-b | pass | pass | pass | pass |
| lists-extension-a | pass | pass | pass | pass |
| lists-extension-b | truncated | truncated | pass | pass |
| lists-greedy-a | truncated | pass | pass | pass |
| lists-greedy-b | pass | pass | pass | reason |
| matrix-degree-a | pass | pass | pass | pass |
| matrix-degree-b | pass | pass | pass | pass |
| matrix-function-a | pass | pass | pass | pass |
| matrix-function-b | pass | pass | pass | pass |
| revision-lists-a | pass | pass | pass | pass |
| revision-lists-b | pass | pass | pass | pass |
| revision-matrix-a | pass | pass | pass | pass |
| revision-matrix-b | first, reason | first, reason | first, reason | truncated |
| union-boundary-a | truncated | check, first, reason | check, first | check, first, reason |
| union-boundary-b | check, first, reason | check, first, reason | check, first, reason | check, first, reason |
| union-distance-a | pass | pass | pass | pass |
| union-distance-b | pass | pass | pass | pass |
| union-extremal-a | pass | pass | pass | pass |
| union-extremal-b | reason | reason | reason | reason |
