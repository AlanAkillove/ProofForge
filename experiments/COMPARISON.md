# 固定预算下的四组对照

运行提交 `5c68fe9`，模型 `deepseek-flash`，思考模式 `enabled`，输出上限 2,048 token，种子 42。
每个条件对每道开发题独立请求一次，不使用工具。所有组均重新采样，包括基线。只改变提示中的约束与流程要求，无法观测模型是否实际按步骤推理。

| 条件 | 正确 | 答错 | 格式异常 | 截断 | 通过率 | 两题全对 | 输入 token | 输出 token | 总 token |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| baseline | 16 | 0 | 0 | 20 | 44.4% | 5/18 | 7,044 | 52,784 | 59,828 |
| constraints | 17 | 0 | 0 | 19 | 47.2% | 5/18 | 7,512 | 54,336 | 61,848 |
| adaptive | 18 | 0 | 0 | 18 | 50.0% | 6/18 | 8,664 | 49,868 | 58,532 |
| procedural | 20 | 0 | 0 | 16 | 55.6% | 8/18 | 8,592 | 49,280 | 57,872 |

## 同题比较

首行是预先指定的主比较。新增指参考组未通过、比较组通过，退步方向相反。未通过包括截断。每两题共享一个母题，同一题材只有三对，不能视为 36 次独立重复。

| 参考组 | 比较组 | 新增 | 退步 | 通过率差（百分点） |
|---|---|---:|---:|---:|
| adaptive | procedural | 2 | 0 | +5.6 |
| baseline | constraints | 1 | 0 | +2.8 |
| constraints | adaptive | 2 | 1 | +2.8 |
| baseline | adaptive | 2 | 0 | +5.6 |
| baseline | procedural | 4 | 0 | +11.1 |

## 各题材通过数

| 题材 | baseline | constraints | adaptive | procedural |
|---|---:|---:|---:|---:|
| independent | 6/6 | 6/6 | 6/6 | 6/6 |
| match | 2/6 | 2/6 | 2/6 | 2/6 |
| permanent | 2/6 | 3/6 | 4/6 | 4/6 |
| progression | 2/6 | 2/6 | 2/6 | 3/6 |
| strong | 2/6 | 2/6 | 2/6 | 2/6 |
| sumfree | 2/6 | 2/6 | 2/6 | 3/6 |

## 逐题状态与输出 token

| 题号 | baseline | constraints | adaptive | procedural |
|---|---|---|---|---|
| independent-1a | pass 206 | pass 196 | pass 163 | pass 173 |
| independent-1b | pass 695 | pass 883 | pass 817 | pass 867 |
| independent-2a | pass 493 | pass 466 | pass 554 | pass 525 |
| independent-2b | pass 150 | pass 255 | pass 124 | pass 236 |
| independent-3a | pass 501 | pass 293 | pass 341 | pass 347 |
| independent-3b | pass 1338 | pass 1989 | pass 613 | pass 522 |
| match-1a | pass 571 | pass 1076 | pass 829 | pass 504 |
| match-1b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| match-2a | pass 578 | pass 803 | pass 571 | pass 734 |
| match-2b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| match-3a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| match-3b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| permanent-1a | pass 908 | pass 648 | pass 546 | pass 742 |
| permanent-1b | pass 805 | pass 942 | pass 894 | pass 758 |
| permanent-2a | truncated 2048 | truncated 2048 | pass 1682 | pass 1923 |
| permanent-2b | truncated 2048 | truncated 2048 | pass 1593 | pass 1804 |
| permanent-3a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| permanent-3b | truncated 2048 | pass 2046 | truncated 2048 | truncated 2048 |
| progression-1a | pass 1214 | pass 1203 | pass 458 | pass 1166 |
| progression-1b | truncated 2048 | truncated 2048 | truncated 2048 | pass 1323 |
| progression-2a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| progression-2b | pass 1904 | pass 1937 | pass 1542 | pass 1121 |
| progression-3a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| progression-3b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| strong-1a | pass 871 | pass 731 | pass 534 | pass 585 |
| strong-1b | pass 968 | pass 1332 | pass 1079 | pass 757 |
| strong-2a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| strong-2b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| strong-3a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| strong-3b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| sumfree-1a | pass 280 | pass 332 | pass 356 | pass 698 |
| sumfree-1b | truncated 2048 | truncated 2048 | truncated 2048 | pass 1478 |
| sumfree-2a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| sumfree-2b | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| sumfree-3a | truncated 2048 | truncated 2048 | truncated 2048 | truncated 2048 |
| sumfree-3b | pass 342 | pass 292 | pass 308 | pass 249 |
