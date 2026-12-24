# 论文衍生题的无技能基线

提交 `f9b724f`，模型 `deepseek-flash`，思考模式 `enabled`，单次输出上限 2048 token。每道开发题计入一份响应，不使用工具。

| 题材 | 题数 | 正确 | 答错 | 格式异常 | 截断 | 两题全对 | 总对数 | Token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| independent | 6 | 6 | 0 | 0 | 0 | 3 | 3 | 4428 |
| match | 6 | 4 | 0 | 0 | 2 | 1 | 3 | 10908 |
| permanent | 6 | 3 | 0 | 0 | 3 | 1 | 3 | 10478 |
| progression | 6 | 3 | 0 | 0 | 3 | 1 | 3 | 10866 |
| strong | 6 | 2 | 0 | 0 | 4 | 1 | 3 | 11211 |
| sumfree | 6 | 3 | 0 | 0 | 3 | 1 | 3 | 9189 |
| 合计 | 36 | 21 | 0 | 0 | 15 | 8 | 18 | 57080 |

输入 7,044，输出 50,036，单次请求耗时中位数 5.33 秒。

## 交付结果与预算

额外请求记录：`progression-3b` 首次请求发生 TimeoutError，重测后计入返回结果。用量和延迟统计不含首次失败的请求，其费用未知。

限额内答对 21/36（58.3%），完整答对 8/18 对（44.4%）。截断 15 次，其中 15 次最终答案为空，15 次推理 token 达到输出上限。

截断、格式异常和答错均记为未通过。截断只能说明在指定预算下没有交付完整答案。本轮不含技能组，无法判断技能增益。

| 目标 | 题数 | 正确 | 答错 | 格式异常 | 截断 |
|---|---:|---:|---:|---:|---:|
| 构造 | 15 | 9 | 0 | 0 | 6 |
| 无解 | 15 | 9 | 0 | 0 | 6 |
| 计算 | 6 | 3 | 0 | 0 | 3 |

## 逐题复核

| 题号 | 目标 | 结果 | 输出 token | 推理 token |
|---|---|---|---:|---:|
| independent-1a | 无解 | pass | 243 | 237 |
| independent-1b | 构造 | pass | 864 | 856 |
| independent-2a | 构造 | pass | 680 | 672 |
| independent-2b | 无解 | pass | 200 | 194 |
| independent-3a | 构造 | pass | 342 | 332 |
| independent-3b | 无解 | pass | 869 | 863 |
| match-1a | 无解 | pass | 679 | 673 |
| match-1b | 构造 | truncated | 2048 | 2048 |
| match-2a | 无解 | pass | 917 | 911 |
| match-2b | 构造 | truncated | 2048 | 2048 |
| match-3a | 无解 | pass | 2006 | 2000 |
| match-3b | 构造 | pass | 1668 | 1659 |
| permanent-1a | 计算 | pass | 817 | 811 |
| permanent-1b | 计算 | pass | 676 | 670 |
| permanent-2a | 计算 | truncated | 2048 | 2048 |
| permanent-2b | 计算 | pass | 1623 | 1617 |
| permanent-3a | 计算 | truncated | 2048 | 2048 |
| permanent-3b | 计算 | truncated | 2048 | 2048 |
| progression-1a | 构造 | pass | 1078 | 1070 |
| progression-1b | 无解 | pass | 1410 | 1404 |
| progression-2a | 无解 | truncated | 2048 | 2048 |
| progression-2b | 构造 | pass | 1388 | 1380 |
| progression-3a | 构造 | truncated | 2048 | 2048 |
| progression-3b | 无解 | truncated | 2048 | 2048 |
| strong-1a | 无解 | pass | 825 | 819 |
| strong-1b | 构造 | pass | 910 | 890 |
| strong-2a | 构造 | truncated | 2048 | 2048 |
| strong-2b | 无解 | truncated | 2048 | 2048 |
| strong-3a | 无解 | truncated | 2048 | 2048 |
| strong-3b | 构造 | truncated | 2048 | 2048 |
| sumfree-1a | 构造 | pass | 267 | 253 |
| sumfree-1b | 无解 | pass | 1575 | 1569 |
| sumfree-2a | 无解 | truncated | 2048 | 2048 |
| sumfree-2b | 构造 | truncated | 2048 | 2048 |
| sumfree-3a | 无解 | truncated | 2048 | 2048 |
| sumfree-3b | 构造 | pass | 279 | 259 |
