# ProofForge 指导方式对照实验

历史对照使用 [RC2 文本快照](fixtures/rc2/)和旧版技能。当前插件的改动见[七项技能的取舍](../docs/skill-decisions.md)。

[三道 Lean 新题的重复采样](REPEAT.md)对照无指导、自主和固定顺序三组的通过率、工具调用与 token 用量，附预先固定的方案和 27 个会话的记录。

[固定操作顺序能帮助模型证明定理吗？](THETA_LAB.md)比较三种指导方式，附 Lean 证明重建、跨文件修复、语义审计和两次工具校准记录。

[Theta 真实项目试验](THETA.md)比较同一模型在四种指导条件下的表现。[成对审计](THETA_PAIR.md)进一步检查题面措辞、评分协议和 Lean 工程中的证明依赖。

[五项技能的选择与执行](TRANSFER.md)记录第四轮的独立路由、无指导对照与本地 Lean 核验。

[三轮实验报告](REPORT.zh-CN.md) 汇总了固定预算、证明审查和技能消融结果，附[逐题数据](results-rc2.csv)和题面勘误说明。

[第三轮技能文本实验](SKILLS_V2.md)加载当时的技能说明，比较旧版、新版和移除部分指导后的表现。

[证明审查实验](REVIEW.md) 包含 24 份成对稿件和两道另行盲评的开放证明题。运行 `python -m experiments.runner --suite review-dev` 可离线检查四组任务。

[论文衍生题库](PAPERS.md) 提供另外 48 道构造与计算题，包含 36 道开发题和 12 道保留题。下文介绍最初的 16 道流程测试题。

## 最初的单轮实验

给模型相同的数学检查建议时，要求按顺序执行，会不会比允许自由选择更容易出错，或者消耗更多 token？

实验只比较单轮提示。每次请求都从空白会话开始，模型看不到判分答案，不能调用外部工具。Python 在本地判分。实验不会执行模型返回的代码。它无法观察模型实际采用了哪些推理步骤，也没有测量 Codex 自动选择技能的能力。

## 本机运行

从仓库根目录用 Python 3.10 或更新版本运行。默认四组只依赖标准库和 Git。离线命令即使检测到密钥也不发请求。

~~~sh
python -m unittest discover -s tests -p test_experiment.py
python -m experiments.runner
python -m experiments.runner --suite pilot --arms baseline constraints adaptive procedural legacy current
~~~

第一条运行判分、接口模拟和续跑测试。第二条安排 4 题 × 4 组。第三条安排 16 题 × 6 组，需要本地 Git 历史包含两个基准提交。离线记录标为 mock，不参加正确率统计。

### 首次联网

在运行进程的环境中配置 DEEPSEEK_API_KEY。不要把密钥写入脚本、命令行参数、聊天、仓库或插件目录。程序不自动加载 .env。若使用 PowerShell，可在同一个终端交互输入并在退出后清除变量。

~~~powershell
$secret = Read-Host "DeepSeek API key" -AsSecureString
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
try {
    python -m experiments.runner --live --max-calls 1
} finally {
    Remove-Item Env:DEEPSEEK_API_KEY
    Remove-Variable secret
}
~~~

先核对实际返回的模型标识、结束原因、答案格式和用量。确认后，在已配置密钥的环境中运行以下命令。再次执行会跳过已保存的题目。

~~~sh
python -m experiments.runner --live --max-calls 15
~~~

--max-calls 仅限制本次启动的新请求次数。默认每次最多生成 2048 个 token，输入另计。默认串行，可用 --workers 选择 1 至 8 个并发请求。不要同时启动相同批次。网络异常时等当前批次结束，保留成功记录并暂停。超时仍可能计费，恢复前请核对账单。空白、格式错误和截断的答案会保留，不挑选重试结果。

## 预先约定的比较

| 组别 | 模型额外收到的内容 |
|---|---|
| baseline | 无额外提示，只有任务和统一的 JSON 输出要求 |
| constraints | 数学正确性与证据范围要求 |
| adaptive | 约束和三条可选建议，顺序自定 |
| procedural | 与 adaptive 相同的约束和建议，要求全部按序完成 |
| legacy | 从 7ac9eda 提取相关 SKILL.md 原文 |
| current | 从 498fed9 提取相关 SKILL.md 原文 |

主比较为 procedural 相对 adaptive 的配对成功率差。若差值为负，说明在这些题目上强制流程组答对得更少。辅助比较包括 constraints 相对 baseline 的变化、adaptive 相对 constraints 的变化以及 token 消耗。旧版和当前版只载入相关文件，可能引用不可用的脚本或要求其他输出格式，因此单独解读。两个历史组没有运行整个插件。

### 样本与判分

每类先放 4 道开发题。smoke 使用每类第一题，包含在 pilot 内，不可把两批样本相加。正式测试前另编保留题，尤其补充更难的数学构造、长依赖链、真实 Lean 陈述和多文件证据冲突。开发题不用于宣称跨模型效果。

| 类别 | 判断标准 | 当前覆盖的限制 |
|---|---|---|
| counter | 对有限整数区间独立枚举，接受任意合法反例，无反例时仅接受 null | 不评价一般性证明 |
| dag | 比较包含变化节点的完整受影响集合，顺序不限，重复计错 | 尚未覆盖无效图 |
| fidelity | 古典逻辑下的语义等价标签 | 不评价证明解释或 Lean 构建 |
| release | 找全证据不足的主张编号 | 使用简化记录，未读真实论文 |

每题内部伪随机排列实验组，默认种子 42 只控制顺序。--repeat 控制独立请求轮数。模型默认 deepseek-flash，思考模式默认 enabled。实验中固定模型、模式和输出上限。若返回模型版本变化，应单独分析。参见 [DeepSeek 接口](https://api-docs.deepseek.com/api/create-chat-completion/) 与 [JSON 输出说明](https://api-docs.deepseek.com/guides/json_mode/)。

### 结果与复核

默认输出在仓库同级的 proofforge-runs 目录。--out 可指定其他位置。请求内容、源码哈希、模式和种子决定批次目录，切换 smoke 与 pilot 会启动不同批次。要完整重跑可指定新目录。

- manifest.json 保存源码指纹、初始 Git 提交、任务顺序和实际发送的请求体。
- 各编号 JSON 保存最终答案、用量、耗时和判分，不保存密钥或模型内部思考内容。
- summary.json 按组汇总状态、token、相对于 baseline 和 adaptive 的配对结果。异常退出后可从已落盘的单题记录恢复。

同一题同一轮形成配对。pass 计 1 分，wrong、invalid、truncated 计 0 分，API 异常不计入配对。gain 是恢复数量减去退步数量再除以有效配对数。比较前先核对 recorded 与 planned 是否相等。只看总分可能掩盖退步，需逐项复查 regressed 样本，特别区分数学错误和格式错误。重复作答不能充当新题。

## 后续决策

1. 先用 1 次真实请求验证连接，再完成 16 次 smoke。检查错误与截断后冻结模型配置。
2. 用 16 题 × 4 组 × 2 轮做初筛，共 128 次请求。先核算开销再加两组历史说明。若普遍满分，增加难例，保留已有结果。
3. 另设仅工具、仅说明和两者结合的实验。固定工具版本，单独评估工具贡献。用未参与调试的新题按题目做配对分析，再考虑置信区间。
4. 用相同材料搭建 5、7、10 个入口的候选包，测自动选择和交接。若合并导致擅改命题或错误批准，先保留原入口。现阶段不替换已发布的技能。
