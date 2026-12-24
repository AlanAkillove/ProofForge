# Research Bench · Theta 试验记录

我们从 [Theta 项目的固定版本](https://github.com/AlanAkillove/theta-nnn-one-lean/tree/c475476fc28828ea94e95ca119b0a0d123e118e8) 选了三道题，观察模型能否自行查找定义、使用计算工具、验证证明并提交答案。三道题各跑一次，主要用于检查评测方法。公开项目可能已出现在训练数据中。

第二轮的[成对审计与完整工程验证](THETA_PAIR.md)记录了提交协议修订、两道新题和措辞对照。以下保留首轮原始评分。

## 首轮结果

请求模型为 `deepseek-flash`，开启思考模式，每轮最多 4096 个输出 token，每题最多五轮，提交占一轮。四组共 50 次请求，API 返回的 total_tokens 合计 68,362，包含重复发送的上下文。组内三个会话互相独立。

| 指导文本 | 跨文件审计 | 反例搜索 | Lean 证明恢复 | 严格通过 | 总 token |
|---|---|---|---|---:|---:|
| 无指导 | 通过 | 截断 | 通过 | 2/3 | 12,409 |
| 新版及配套资料 | 通过 | 通过 | 通过 | 3/3 | 16,503 |
| 旧版正文 | 通过 | 通过 | 缺提交字段 | 2/3 | 22,864 |
| 新版正文 | 通过 | 截断 | 缺提交字段 | 1/3 | 16,586 |

按题预先指定技能，映射见 [theta.py](theta.py)。新版完整组附带语义审计说明、反例报告模板或 Lean 追踪说明。正文组只加载 SKILL.md。这次没有测试自动选技能。

最值得改进的是提交协议。两份耗尽轮次的证明都写出了 `unfold defectOf` 和 `omega`，重新送入 Lean 均通过，只缺少外层 `final` 字段。四组的审计回答也都曾直接返回答案，随后补交成功。下轮应将符合唯一答案结构的响应直接视为提交，分别记录格式、预算和数学正确性。沿用本轮原始规则时，四个未通过会话中没有一个提交了可判定为数学错误的最终答案。样本不足以据此删减技能。

[逐会话结果](theta-results.csv) 保留原始状态。valid_bare_answer 只在轮次耗尽后检查最后一条裸答案。[逐轮操作](theta-actions.jsonl) 保留解析后的动作、停止原因和用量，空响应和无法解析的内容统一记为 null。回放可以验证评分，不能复现模型采样。

## 题目与证据

- **审计**。从 ThetaCographicCard、ThetaGraph 和 WhitneyIdentify 提供节选。分类证明直接调用 whitneyNDual_logConcavity_classification。删除合并两个方向的定理仍保留 N_indep_of_connected 和 connected_of_N_indep。graphicTheta 通过 M 定义为 N 的对偶。评分检查这五项事实。本轮没有重编译删除定理后的完整 Mathlib 工程。
- **搜索**。从 LowDegree 的三个低次系数直接计算整数差，在 2 到 40 中首次为负的位置是 n = 26，Whitney 秩为 74。前后两个差值分别为 6,568,923,750 和 −14,546,142,650。测试另用 DefectTwo 的六次多项式逐点核对。工具每次最多返回十个连续点，评分检查数值，未要求模型给出穷尽搜索证书。
- **恢复**。从 WhitneyTransfer 提取 defectOf_pred 原声明、rankM 和 defectOf，在独立临时目录用 Lean 4.31.0 检查。固定声明，仅允许有限的算术与化简策略，禁止任意 Lean 命令。该题只测试自然数下标变换。

模型通过 JSON 请求读取内存中的节选，无法指定系统路径。节选由 git show 读取固定提交，不加载工作树、README、编译缓存或被移除的证明。原始响应保存在仓库外。模型没有终端权限。

## 本地复核

在 ProofForge 仓库根目录执行，使用 Python 3.10+，将 Lean 4.31.0 加入 PATH，或通过 --lean 指定该版本的可执行文件。

```powershell
git clone https://github.com/AlanAkillove/theta-nnn-one-lean.git ../theta-source
python -m experiments.theta_run --source ../theta-source --replay --strict --csv ../replay.csv
git diff --no-index experiments/theta-results.csv ../replay.csv
$env:THETA_SOURCE = (Resolve-Path ../theta-source).Path
python -m unittest discover -s tests -p test_theta.py
```

默认只读取本地缓存，缺失记录显示 pending。使用 --replay 可离线重判上述 50 条记录。真实调用需要 DEEPSEEK_API_KEY，以下命令最多新增 60 次请求。相同输出目录会复用匹配的请求，独立重复实验应更换目录。

```powershell
python -m experiments.theta_run --source ../theta-source --live --strict --max-calls 60 --out ../theta-repeat-01
```

## 扩展到 20 题的计划

本轮完成下表中标记为已跑的三题。其余题目需要先锁定参考证据，再交给模型。

| 方向 | 任务 | 评判依据 |
|---|---|---|
| 命题界定 | 正内部秩范围、n = 1 空区间、缺陷与秩换元 | 量词和边界实例 |
| 反例 | 首个负差值（已跑）、严格正性边界、错误的秩偏移 | 独立整数计算与最小性证书 |
| 证明设计 | 低次系数展开、六次多项式符号、分类向 Whitney 数转移 | 逐步核对引理和假设 |
| Lean | defectOf_pred（已跑）、后继换元、正缺陷、三项不等式转移 | 固定声明与工具链检查 |
| 依赖分析 | 分类定理的传递依赖、移除识别假设后的影响 | 声明依赖与隔离构建 |
| 语义审计 | 删除等价定理（已跑）、丢失单向证明、替换图模型 | 成对设置有缺陷与无缺陷版本 |
| 综合审查 | 核对论文主结论、核对文献前提与形式化覆盖范围 | 原文定位与独立人工复核 |

下一批先做两个相近的审计变体。一个只移除便捷定理，另一个同时移除某一方向的论证，并检查是否存在替代证明。先建立可复核的构建记录，再测试模型能否区分两种情况。
