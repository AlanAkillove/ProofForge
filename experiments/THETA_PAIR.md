# Theta 第二轮实验

同一组 Lean 声明，问“反向蕴含由哪条引理提供”时，8 个会话里有 3 个给出了完整答案。把反向蕴含写成 `(N n).Indep I → ConnectedAfterDelete hn I` 后，8 个会话全部答对。两轮中，所有会话都正确判断了关键的基数上界引理是否存在。

这组题适合作为评测系统的回归测试。每种条件只采样一次，明确方向的题面又是在查看首次结果后增加的，无法分离措辞和采样波动的影响，也不足以区分技能优劣。

## 先复核评分

[首轮](THETA.md)有 50 条操作记录。现在默认接受字段集合与题目完全一致的裸答案，第一次提交即终止，错误答案同样终止。混入读文件操作的回答不会被当作裸答案。使用 `--strict` 可以恢复旧规则。

| 口径 | 通过 | 轮次耗尽 | 输出截断 |
|---|---:|---:|---:|
| [原始评分](theta-results.csv) | 8 | 2 | 2 |
| [按首次完整答案重判](theta-rescored.csv) | 10 | 0 | 2 |

两份新增通过的证明均通过 Lean。重判只消费原会话到第一次提交为止的记录，表中的轮数和 token 代表该段历史，原始账单不变。重判没有调用模型。

## 两道成对题

从 [Theta 固定版本](https://github.com/AlanAkillove/theta-nnn-one-lean/tree/c475476fc28828ea94e95ca119b0a0d123e118e8) 提取五个模块的声明。两题均删除等价定理和正向引理 N_indep_of_connected。模型只能根据提供的声明判断现有证明材料是否齐全。

- case01 另移除 ncard_le_three_of_connected。由连通性仍能得到单射性，但使用 N_indep_iff' 还需要证明 I.ncard ≤ 3。
- case02 保留该基数上界。把它与 injOn_of_connected 给出的单射性合并，就能通过 N_indep_iff' 重建正向证明。

两题均保留 connected_of_N_indep 和模型分类定理。通过要求五个字段全部正确，分别检查分类是否成立、反向引理、单射引理、独立性判据和基数引理。原措辞下五次失分均因反向引理填为 null。

| 指导条件 | 原措辞 | 明确方向 |
|---|---:|---:|
| 无指导 | 0/2 | 2/2 |
| 旧版正文 | 1/2 | 2/2 |
| 新版正文 | 1/2 | 2/2 |
| 新版与语义审计说明 | 1/2 | 2/2 |

沿用首轮 deepseek-flash 的思考模式、4096 token 单轮输出上限与五轮预算。两次运行只调整了方向说明，均允许裸答案。模型可以读节选，完整构建由评测端独立完成。

- [原措辞操作](theta-pair-actions.jsonl)与[评分](theta-pair-results.csv)共 18 次请求、25,982 token。
- [明确方向操作](theta-explicit-actions.jsonl)与[评分](theta-explicit-results.csv)共 20 次请求、27,565 token。

## 离线复核

按[首轮说明](THETA.md)准备源码和 Lean 4.31.0。运行以下命令不需要密钥，最后一项测试会对照仓库中的四份 CSV。

```powershell
python -m experiments.theta_run --source ../theta-source --replay
python -m experiments.theta_run --source ../theta-source --replay --paired
python -m experiments.theta_run --source ../theta-source --replay --paired --explicit
$env:THETA_SOURCE = (Resolve-Path ../theta-source).Path
python -m unittest discover -s tests -p test_theta.py
```

要重新采样，将 --replay 换成 --live --max-calls 40，指定新的 --out 目录和未使用的 --actions 文件名。每组措辞各有八个会话，分别计入请求上限。

## 在完整工程里检查证明

Lean 4.31.0 构建了根模块及全部 44 个导入模块，Lake 报告 1,204 项任务完成。上游存在风格和弃用警告。随后对完整源文件的临时副本进行了六次独立编译。

| 修改 | 实际结果 |
|---|---|
| 在 WhitneyTransfer 中用 `unfold defectOf` 和 `omega` 替换 defectOf_pred 的证明 | 整份文件通过 |
| 仅删除 connectedAfterDelete_iff_N_indep | 分类证明通过 |
| case01 删除正向引理、等价定理和基数上界 | 分类证明通过 |
| case01 加回原正向证明与等价定理 | 仅报 `lean.unknownIdentifier`，缺少 ncard_le_three_of_connected |
| case02 只删除正向引理和等价定理 | 分类证明通过 |
| case02 加回原正向证明与等价定理 | 通过 |

这说明模型上的分类与图论解释需要分别核验。case01 的失败定位了原证明中缺少的依据，其他证明路线是否可行仍需另行研究。原始 Theta 项目本身包含该依据。

使用单独的克隆，以保留现有工作树和依赖版本。首次运行需要联网获取锁定的依赖和缓存。以下示例在 ProofForge 仓库根目录运行，要求 Lean 和 Lake 均来自 4.31.0。

```powershell
git clone https://github.com/AlanAkillove/theta-nnn-one-lean.git ../theta-build
git -C ../theta-build checkout --detach c475476fc28828ea94e95ca119b0a0d123e118e8
Push-Location ../theta-build
try {
    $modules = Get-Content ThetaNNNOne/*.lean | Select-String '^import Mathlib' |
        ForEach-Object { $_.Line.Split(' ')[1] } | Sort-Object -Unique
    lake exe cache get @modules
} finally {
    Pop-Location
}
python -m experiments.theta_build --source ../theta-build
```

[验证脚本](theta_build.py)先检查提交和工作树，再构建根模块及其全部导入。每次改动只写入独立目录的临时文件，保留原模块的上游导入，不导入待替换模块自身。检查范围是 Lean 声明和证明的编译，不涉及静态库链接。反例检查只接受指定的缺失标识符错误，其他编译失败均会中止验证。
