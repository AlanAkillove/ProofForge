# 固定操作顺序能帮助模型证明定理吗？

在最后一次证明实验中，三组都交出了 Lean 接受的证明。自主组用了三轮，固定顺序组用了四轮，无指导组用了五轮。自主组一次读完题目和依据，固定顺序组分两轮读取，两组都只检查了一次草稿。多出的一轮正好来自阅读顺序。无指导组则花了更多轮次修改草稿。

这个结果支持在后续试验中保留自主选取文件的空间。每种条件只有一次同题采样，尚不能据此判断哪种方法通常更准确或更省钱。

## 设计

本轮沿用 [Theta 固定版本](https://github.com/AlanAkillove/theta-nnn-one-lean/tree/c475476fc28828ea94e95ca119b0a0d123e118e8)。模型是 deepseek-flash，开启思考模式。每次请求最多 4096 个输出 token，每个会话五轮，读取、检查和提交各占一轮。每个条件使用相同的文件节选、工具和评分标准。

| 条件 | 模型获得的指导 |
|---|---|
| baseline | 题目与工具说明 |
| adaptive | 另加新版 formalize-lean 或 audit-formalization 及相应参考资料 |
| ordered | 在 adaptive 上要求先读目标，再读其他文件，最后检查草稿或查询边界 |

操作顺序写入提示，执行器没有强制拦截偏离顺序的动作。首次实验中，固定顺序组修复时跳过检查，等价审计时合并读取了文件。分组反映收到的指令，实际操作见记录。模型在受限的 JSON 工具中选择动作，无法浏览整个仓库或执行终端命令。

### 四个任务

- **derive**。给定 Whitney 对应关系和 n ≥ 26，证明正内部秩上的对数凹性恰好等价于 i ≠ rankM n − 2。模型自行选择引理、构造证明，并可把草稿送入 Lean。评分在导入 WhitneyTransfer 的新文件里编译固定命题。
- **repair**。在 WhitneyIdentify 中删除调用分类定理时所需的对应关系参数。模型可以阅读编译诊断和跨文件声明。修复必须通过整份 WhitneyIdentify 文件的编译，包括后续声明。
- **audit1**。候选命题要求 i < whitneyOf n 2，漏掉了一部分内部秩。最小分离实例为 n = 26、i = 74，此时秩为 76。要求给出这个实例。
- **audit2**。对照命题要求 i < rankM n，与自然数上的 i + 1 ≤ rankM n 等价。两份候选命题都能编译。审计评分检查等价判断和见证，另用 Lean 验证边界与最小性。

### 首次实验

| 条件 | 证明 | 修复 | 缩小范围 | 等价改写 | 总 token |
|---|---|---|---|---|---:|
| 无指导 | 语法过滤 | 通过 | 通过 | 通过 | 16,901 |
| 自主 | 轮次耗尽 | 通过 | 通过 | 通过 | 21,519 |
| 固定顺序 | 语法过滤 | 通过 | 通过 | 通过 | 21,543 |

[39 条动作](theta-lab-actions.jsonl)与[12 个会话评分](theta-lab-results.csv)保留首次执行结果。证明工具当时只允许部分符号和局部变量，误拦了合法 Lean 表达式。放宽这些限制后对原文进行离线检查，得到以下诊断。

- 无指导组把 26 ≤ n 的证明直接传给需要 1 ≤ n 的参数，Lean 报类型不匹配。
- 自主组最后一次发出的是检查请求，草稿通过 Lean，但没有剩余轮次提交。回放保留轮次耗尽的状态。
- 固定顺序组的最终证明通过 Lean。原始失分由评测器引起。

### 两次证明复测

首次复测扩展了符号和变量范围，并提醒模型第五轮要提交。无指导组与自主组均通过。固定顺序组两次草稿使用了过滤器未收录的 `unfold defectOf at h`。离线编译确认两份草稿都正确，最终提交反而漏写了赋值符号。见[13 条动作](theta-derive-actions.jsonl)和[评分](theta-derive-results.csv)。

第二次复测允许 `at`，保留相同题面和预算。以下是[12 条动作](theta-derive-fixed-actions.jsonl)与[评分](theta-derive-fixed-results.csv)的汇总。

| 条件 | Lean 验收 | 读取轮数 | 检查请求 | 含提交总轮数 | 总 token |
|---|---|---:|---:|---:|---:|
| 无指导 | 通过 | 1 | 3 | 5 | 8,829 |
| 自主 | 通过 | 1 | 1 | 3 | 5,404 |
| 固定顺序 | 通过 | 2 | 1 | 4 | 6,694 |

三次运行合计 64 次 API 请求，104,265 token，包含重复上下文。两次复测都在看到失败样本后进行，改变了工具可接受的输入范围。它们属于评测器校准，不能合并计算技能胜率。当前工具仍限定八行平铺策略和有限词汇。语法过滤只表示超出工具能力。

## 本地复核

先按[完整工程说明](THETA_PAIR.md)准备构建目录，并将 Lean 4.31.0 加入 PATH。以下命令均不调用模型。回放自动使用各轮当时的语法规则，最后两行检查原始草稿并核对评分文件。

```powershell
$env:THETA_BUILD = (Resolve-Path ../theta-build).Path
python -m experiments.theta_run --source $env:THETA_BUILD --lab --replay
python -m experiments.theta_run --source $env:THETA_BUILD --derive --before-at --replay
python -m experiments.theta_run --source $env:THETA_BUILD --derive --replay
python -m experiments.theta_lab --source $env:THETA_BUILD
python -m unittest discover -s tests -p test_theta_lab.py
```

新采样默认使用修正后的工具。用 --live --max-calls 60 替换 --replay 可运行四题，单题 --derive 最多需要 15 次请求。设置 DEEPSEEK_API_KEY，使用新的 --out 目录和未占用的 --actions 文件名保存独立样本。原始响应仅保存在本地缓存。

下一轮宜冻结工具规则，预先选择不同证明结构的未测题，按题重复采样。分别统计首次出现可编译草稿的轮次、最终提交成功率和工具拒绝次数。
