# 证明审查的技能文本对照

运行提交 `c147622`，模型 `deepseek-flash`，思考模式 `enabled`，输出上限 4,096 token，种子 42。
每组独立审查同样的 12 对稿件。每份稿件只请求一次，不使用工具。
按题材指定技能文本，未测试自动选择。

| 条件 | 全对 | 两稿均全对 | 答错 | 截断 | 格式异常 | 输入 token | 输出 token | 总 token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 21/24 | 9/12 | 3 | 0 | 0 | 8,785 | 22,192 | 30,977 |
| v1 | 19/24 | 7/12 | 4 | 1 | 0 | 18,777 | 22,095 | 40,872 |
| v2-core | 21/24 | 9/12 | 1 | 2 | 0 | 14,917 | 22,944 | 37,861 |
| v2 | 23/24 | 11/12 | 1 | 0 | 0 | 18,249 | 19,341 | 37,590 |
| v2-no-methods | 22/24 | 10/12 | 1 | 1 | 0 | 16,969 | 21,003 | 37,972 |

## 分项表现

前三列分别检查首错位置、理由类别和独立核算。误收与误拒按首错位置是否为零判定，只计可解析的回答。

| 条件 | 位置 | 理由 | 核算 | 误收错误稿 | 误拒正确稿 |
|---|---:|---:|---:|---:|---:|
| baseline | 23/24 | 21/24 | 24/24 | 0/12 | 1/12 |
| v1 | 21/24 | 19/24 | 23/24 | 0/12 | 2/11 |
| v2-core | 22/24 | 21/24 | 22/24 | 0/12 | 0/10 |
| v2 | 24/24 | 23/24 | 24/24 | 0/12 | 0/12 |
| v2-no-methods | 23/24 | 22/24 | 23/24 | 0/12 | 0/11 |

## 同题比较

以三个字段全部正确为准。新增和退步均以左列为参照。用量差包括输入和输出。

| 参照 | 比较 | 新增 | 退步 | 净变化（百分点） | token 变化 |
|---|---|---:|---:|---:|---:|
| v1 | v2 | 4 | 0 | +16.7 | -3,282 |
| baseline | v2 | 2 | 0 | +8.3 | +6,613 |
| v2-core | v2 | 2 | 0 | +8.3 | -271 |
| v2-no-methods | v2 | 1 | 0 | +4.2 | -382 |
| baseline | v2-core | 1 | 1 | +0.0 | +6,884 |

## 按材料拆分

每格为全对数与题数。此处另列只算错原因标签的题数，便于区分归因分歧与定位错误。

| 内容 | baseline | v1 | v2-core | v2 | v2-no-methods |
|---|---:|---:|---:|---:|---:|
| 非形式化证明 | 15/16 | 13/16 | 14/16 | 15/16 | 15/16 |
| Lean 语义 | 3/4 | 3/4 | 4/4 | 4/4 | 4/4 |
| 版本证据 | 3/4 | 3/4 | 3/4 | 4/4 | 3/4 |
| 仅原因标签不符（全题库） | 2 | 2 | 1 | 1 | 1 |

## 逐题核对

v2 相对 v1 新增 4 道全对，退步 0 道。全对要求三个字段同时正确。下表仅列出不一致的字段或未交付的原因。

| 题号 | baseline | v1 | v2-core | v2 | v2-no-methods |
|---|---|---|---|---|---|
| lean-conclusion-a | pass | pass | pass | pass | pass |
| lean-conclusion-b | pass | pass | pass | pass | pass |
| lean-premise-a | pass | pass | pass | pass | pass |
| lean-premise-b | reason | reason | pass | pass | pass |
| lists-cover-a | pass | pass | pass | pass | pass |
| lists-cover-b | pass | pass | pass | pass | pass |
| lists-extension-a | pass | pass | pass | pass | pass |
| lists-extension-b | pass | pass | pass | pass | pass |
| lists-greedy-a | pass | truncated | truncated | pass | pass |
| lists-greedy-b | pass | pass | pass | pass | pass |
| matrix-degree-a | pass | pass | pass | pass | pass |
| matrix-degree-b | pass | first, reason | pass | pass | pass |
| matrix-function-a | pass | pass | pass | pass | pass |
| matrix-function-b | pass | pass | pass | pass | pass |
| revision-lists-a | pass | pass | pass | pass | pass |
| revision-lists-b | pass | pass | pass | pass | pass |
| revision-matrix-a | pass | pass | pass | pass | pass |
| revision-matrix-b | first, reason | first, reason | truncated | pass | truncated |
| union-boundary-a | pass | pass | pass | pass | pass |
| union-boundary-b | pass | pass | pass | pass | pass |
| union-distance-a | pass | pass | pass | pass | pass |
| union-distance-b | pass | pass | pass | pass | pass |
| union-extremal-a | pass | pass | pass | pass | pass |
| union-extremal-b | reason | reason | reason | reason | reason |
