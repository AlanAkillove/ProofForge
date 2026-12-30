<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/forge-dark.svg">
  <img src="assets/forge-light.svg" alt="ProofForge · K6" width="100%">
</picture>

# ProofForge

[English](README.md) · [技能指南](docs/skills-v2.md) · [实验报告](experiments/README.md) · [版本记录](CHANGELOG.md)

写论文时，如果一个引理改了条件，哪些结论需要重新检查？如果 Lean 编译通过了，怎么知道它证明的就是原来的命题？

ProofForge 提供七项 Codex 技能，帮助研究者从澄清猜想到审阅论文。配套的 Python 工具可以追踪证明依赖、复算有限枚举结果，并检查 Lean 声明及其使用的公理。

## 用两条命令检查一个猜想

把六个点两两相连，每条边涂成红色或蓝色。无论怎样染色，至少会出现几个三边同色的三角形？

页首的图里恰好有两个，所以不能保证有三个。要知道能否保证有两个，可以直接枚举。使用 Python 3.10 或更高版本，在仓库根目录运行以下命令。这个例子无需安装 Lean 或配置 API 密钥。

~~~sh
python -m pip install -r requirements-dev.txt
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

输出中的 `checked: 32768` 表示程序检查了全部染色。六个点之间有 15 条边，每条边有两种选择，一共有 2¹⁵ 种染色。`minimum: 2` 表示每种染色至少都有两个同色三角形，页首的图正好达到了这个下界。

把命令中的两处 `k6-2` 都改成 `k6-3`，就会发现 1,760 种染色不满足新命题。程序以退出码 1 结束。[查看反例和目标不一致的例子](docs/claim-review.md)。

## 修改证明后，哪些地方需要复查？

在[版本对比示例](docs/revision-review.md)里，主定理 `T0` 用到了计算结果 `C1`。替换计算记录后，即使重新枚举得到相同的数字，ProofForge 也会沿着 `C1 → T0` 标出受影响的定理。审阅者可以据此核对新记录是否仍然支持原结论。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/flow-zh-dark.svg">
  <img src="assets/flow-zh-light.svg" alt="版本对比与 Lean 检查" width="100%">
</picture>

[偶数平方示例](examples/even-square/)展示了从数学命题、引理到 Lean 声明的对应关系。安装 Lean 4.32.0 和 Lake 后，在可信的仓库副本中运行 `python scripts/audit_lean.py --fixture even-square`，即可检查声明及其公理依赖。定理的变量范围、假设和结论是否与原文一致，还需要逐项比对。[阅读 Lean 检查指南](docs/lean-audit.md)。

## 在 Codex 中使用

如果你的 Codex CLI 支持本地插件市场，在干净的仓库根目录执行以下命令。安装时会复制整个仓库，请将私人文件和虚拟环境放在目录外。

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

新建任务后，可以试着说：“请用 `$proof-forge:develop-proof` 查看 demo/revisions/base，找出哪些结论依赖 C1。”

| 你想解决的问题 | 对应技能 |
|---|---|
| 命题的量词、定义域和边界条件是否明确？ | `define-problem` |
| 引用的定理是否支持这一步推导？ | `verify-literature` |
| 能否找到反例，给出的反例是否合法？ | `find-counterexamples` |
| 如何比较证明路线、证明引理或追踪修改影响？ | `develop-proof` |
| 如何把命题写成 Lean 声明，或修复失败的证明？ | `formalize-lean` |
| 形式化是否忠实于原文，依赖了哪些公理？ | `audit-formalization` |
| 证明、论文或发布材料还有哪些缺口？ | `review-research` |

已有项目可以先运行 `python scripts/project_status.py examples/even-square`，再把示例路径换成自己的研究目录。[迁移指南](docs/skills-v2.md)列出了旧版 14 个入口与新版七项技能、一个状态命令之间的对应关系。

## 这些设计经过了哪些验证？

- **版本检查**。在一个五节点证明图的 11 次修改中，逐次全量复查需要检查 55 个节点。按依赖关系追踪共标出 15 个节点。运行 `python evaluation/run.py` 可复现[固定用例](evaluation/)。
- **模型对照**。在[27 个 Lean 会话](experiments/REPEAT.md)中，自主选择步骤和固定顺序两组均通过 9 次，分别使用 22 轮和 37 轮。无指导组的 token 总用量最低。实验覆盖三道题，每题每组重复三次。
- **真实工程**。[Theta 项目实验](experiments/THETA_PAIR.md)展示了移除连接图论与形式模型的引理后，分类定理为什么仍能编译。该项目使用 Lean 4.31.0。

上述实验使用改写前的技能文本。[七项技能的取舍](docs/skill-decisions.md)说明了 0.2.0-rc.3 调整了哪些内容，以及哪些效果仍待验证。

## 仓库结构

| 目录 | 内容 |
|---|---|
| [plugin/skills](plugin/skills/) · [scripts](scripts/) | 当前插件技能与本地命令 |
| [examples](examples/) · [demo](demo/) | 完整研究示例与审查工具的输入样本 |
| [schemas](schemas/) · [skills](skills/) | 记录格式、旧版模板和兼容脚本 |
| [evaluation](evaluation/) · [experiments](experiments/) | 固定用例、模型对照实验和回放数据 |
| [docs](docs/) · [tests](tests/) | 使用指南与回归测试 |

[贡献指南](CONTRIBUTING.md) · [安全说明](SECURITY.md) · [获取帮助](SUPPORT.md) · [行为准则](CODE_OF_CONDUCT.md) · [MIT 许可](LICENSE)
