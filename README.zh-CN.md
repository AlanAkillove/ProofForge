<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/forge-dark.svg">
  <img src="assets/forge-light.svg" alt="ProofForge · K6" width="100%">
</picture>

# ProofForge

[English](README.md)

ProofForge 帮你审阅数学证明的修改。它可以对照原题检查新稿中的结论，找出哪些推理依赖改动过的材料，还能在本地重跑计算、核验反例。你可以直接运行 Python 脚本，也可以在 Codex 中使用这些工具。

## 一个关于三角形的问题

把六个点两两相连，每条边涂成红色或蓝色。三条边颜色相同的三角形叫作单色三角形。无论怎么涂色，至少能找到几个这样的三角形？

答案是**两个**。页眉画出了恰好只有两个单色三角形的例子。实线和虚线代表两种颜色，两个单色三角形共用中间那条竖直的边。这幅图说明“至少三个”不成立。那怎么知道“至少两个”一定成立？

六个点之间共有 15 条边，每条边有两种颜色可选，所以一共只有 2¹⁵ = 32,768 种涂法。我们可以逐一检查。

在仓库根目录下，用 Python 3.10 或更高版本运行以下命令。

~~~sh
python -m pip install -r requirements-dev.txt
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

结果中的 `minimum` 是所有涂法中单色三角形数量的最小值。把命令里的两处 `k6-2` 都换成 `k6-3`，程序会找出 1,760 种反例，并用独立的检查程序核对[其中一种涂法](tests/candidate.json)。确认反例有效后，命令返回退出码 1。

这里有个容易忽略的区别。假如原题只要求证明“至少一个”，改稿却写成了“至少两个”，新结论虽然正确，原来的计算却只检查了有没有单色三角形。ProofForge 会先指出题目变了。确认要研究新命题后，再按新的要求计算。这三种情形都可以[在本地复现](docs/claim-review.md)。

## 修改证明后，哪些地方需要重看？

在[这个例子](docs/revision-review.md)里，主定理 `T0` 引用了计算结果 `C1`。如果有人替换了计算结果文件，ProofForge 会在报告中标出 `C1 → T0`。即便重新计算得到了相同的答案，审阅者也能看到哪份材料变了。没有引用这份材料的引理可以保留原来的审阅结果。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/flow-zh-dark.svg">
  <img src="assets/flow-zh-light.svg" alt="版本审阅和独立 Lean 审查的流程" width="100%">
</picture>

要比较两个版本，先把证明中的引理、计算和定理写进一张 JSON 依赖图，记录每一步引用了哪些前提。请在两版中沿用相同的节点编号，并核对程序读取的条件是否与原题一致。

### 复查范围有多大？

我们用一张包含五个节点的证明图设计了 12 个测试用例。其中一个保留原样，其余 11 个分别改动了假设、证据文件或证明中的其他内容。每次改动都重看全部五个节点，就要检查 **55 次**。按依赖关系追踪改动，总共只需检查 **15 次**，每个用例选出的节点都与预期一致。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/review-dark.svg">
  <img src="assets/review-light.svg" alt="55 → 15" width="100%">
</picture>

[完整结果](evaluation/results.json)还列出了六个单独测试命题的用例。可以用下面两条命令复现评测并运行单元测试。

~~~sh
python evaluation/run.py
python -m unittest discover -s tests
~~~

## 用 Lean 检查证明

仓库里的 Lean 示例证明了“偶数的平方仍是偶数”。安装 Lean 4.32.0 后，可以运行下面的命令，检查证明的类型是否与命题相符，以及证明用到了哪些公理。

~~~sh
python scripts/audit_lean.py --fixture even-square
~~~

[另一个示例](docs/lean-audit.md)展示了为什么这一步有用。示例中的两个定理都能通过编译，其中一个用 `sorry` 留下了未完成的证明，另一个直接把 `False` 声明为公理。检查结果分别列出了 `sorryAx` 和 `magic`，便于定位问题。Lean 和 Lake 可以执行代码，请在可信的仓库副本中运行。

## 在 Codex 中使用

插件提供 [14 个技能](docs/mvp-usage.md)，可以帮你整理问题、寻找反例、梳理证明和审阅修改。如果你的 Codex CLI 支持本地插件市场，请在干净的仓库根目录中运行以下命令。安装时会打包整个目录，请把虚拟环境和私人文件放在仓库外。

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

安装后，开启新任务，向 Codex 提问。

> 请用 `$build-proof-dag` 检查 Ramsey 示例。如果计算结果 C1 变了，哪些结论需要复查？

---

[贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md) · [支持](SUPPORT.md) · [行为准则](CODE_OF_CONDUCT.md) · [变更日志](CHANGELOG.md) · [MIT 许可证](LICENSE)
