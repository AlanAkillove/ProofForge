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

## AI 证明精读内核与 QwenPaw 插件（v0.2）

除七项 Codex 技能外，ProofForge 提供零外部依赖的 Python 确定性核验内核（[`proofforge/`](proofforge/)）及自包含的 [QwenPaw 插件](qwenpaw_plugin/proofforge/)（CI 锁定验证 `qwenpaw==2.3.1.post1`），在帮读者发现 AI 证明错误的同时避免制造新的错误信任：

- **两层适用性核验（`finite_graph_check`、`eval_exact`）**：先计算确定性对象性质，再仅在提供结构化 `target_claim` 时输出适用性结论（`applicable` / `premise_not_satisfied` / `unassessed`）。图算法已通过独立并查集 + 三元组枚举对 $n=1\dots 6$ 全部 **33,867** 张带标号简单图全量交叉验证（0 不一致）。
- **防伪证据账本（`EvidenceLedger`）**：严格区分记录存在（`record_found`）、执行成功（`execution_successful`）、上下文绑定（`binding_status`）与证据可用性（`usable_as_evidence`），自动拦截失败记录、改稿过期（`STALE_DRAFT`）、作用域越界（`SCOPE_MISMATCH`）及不适用（`inapplicable`）引用。
- **来源可信度隔离（`index_proof`）**：原始 UTF-8 `draft_sha256` 与 Unicode 偏移锚定，禁止模型自行声明 `host_raw` 或无文件读取路径的 `user_file`。
- **二部 AND/OR 依赖追踪（`trace_step`）**：分离数学真假状态与证明材料可用性（`provided`/`missing`/`stale`），避免把缺失引理误标为“已被数学反驳”。

### 真实多轮端到端交互实录（DeepSeek-Chat + ProofForge）

完整未编辑多轮实录与可审计会话账本：[docs/demos/e2e-transcripts-deepseek.md](docs/demos/e2e-transcripts-deepseek.md) · [`e2e_ledger.jsonl`](docs/demos/e2e_ledger.jsonl)。

| 演示案例 | 原稿陷阱 / 用户追问 | ProofForge 核验与拦截机制 |
|---|---|---|
| [Demo 1：案例 D 哑铃图与跨边改稿](docs/demos/e2e-transcripts-deepseek.md#demo-1-case-d) | AI 偷换顶点三角形覆盖 ($P_V$) 与边覆盖 ($P_E$)；用户加跨边 `(1,4)` 改稿 | `check_graph` 两层反驳 + `trace_step` 保留 `L3` + `verify_evidence` 拦截 `STALE_DRAFT` |
| [Demo 2：案例 A $K_6$ 局部 vs 全量穷举](docs/demos/e2e-transcripts-deepseek.md#demo-2-case-a) | 星形染色反驳顶点 0 的步骤 `S2`，但不能反驳全图 $\ge 2$ 下界 | `verify_evidence` 拦截 `SCOPE_MISMATCH` + `validate_k6_bound` 穷举 32,768 种染色 |
| [Demo 3：Lean 忠实度 + Theta 缺失引理](docs/demos/e2e-transcripts-deepseek.md#demo-3-lean-theta) | 无编译日志 Lean 签名 vs Mathlib `Connected`；Theta 缺失 `ncard_le_three_of_connected` | 忠实度/可信度分离 + `trace_step` 标为 `blocked_missing_material`（非反驳） |

## 这些设计经过了哪些验证？

- **阶段 4 128 次 DeepSeek 正式对照实验**：在 16 道严格隔离正式题 × 4 组（`native`、`skill_only`、`native_python`、`skill_proofforge`）× 2 次重复实验中，4 组均达成 **32/32 (100%) `COMPLETE`** 有效覆盖并通过匿名盲审。`skill_proofforge` 原命题真假判断 **32/32 (100%)**、错误接受 **0/20**、显式锚点题首错定位 **17/18 (94.4%)**（高于 `native_python` 的 14/18），并在实战中自动拦下模型对一条 `inapplicable` 证据 ID 的误引用。详见 [docs/product/eval-report-deepseek-formal-128.md](docs/product/eval-report-deepseek-formal-128.md)。
- **版本检查**：在一个五节点证明图的 11 次修改中，逐次全量复查需要检查 55 个节点。按依赖关系追踪共标出 15 个节点。运行 `python evaluation/run.py` 可复现[固定用例](evaluation/)。
- **历史模型对照**：在[27 个 Lean 会话](experiments/REPEAT.md)中，自主选择步骤和固定顺序两组均通过 9 次，分别使用 22 轮和 37 轮。
- **真实工程**：[Theta 项目实验](experiments/THETA_PAIR.md)展示了移除连接图论与形式模型的引理后，分类定理为什么仍能编译。该项目使用 Lean 4.31.0。

## 仓库结构

| 目录 | 内容 |
|---|---|
| [proofforge](proofforge/) · [qwenpaw_plugin/proofforge](qwenpaw_plugin/proofforge/) | 零依赖确定性核验内核与自包含 QwenPaw SDK 插件 |
| [plugin/skills](plugin/skills/) · [scripts](scripts/) | Codex 技能、CLI 工具（`proof_reading.py`）与 4 组自动化实验 Runner（`run_eval_experiment.py`） |
| [examples](examples/) · [demo](demo/) | 完整研究示例（含自包含 Lean 4 [`triangle-bridge`](examples/triangle-bridge/)）与审查输入样本 |
| [schemas](schemas/) · [skills](skills/) | 记录格式、旧版模板和兼容脚本 |
| [evaluation](evaluation/) · [experiments](experiments/) | 严格隔离的开发/正式精读基准集、128 次 DeepSeek 实验产物与历史回放数据 |
| [docs](docs/) · [tests](tests/) | 使用指南、端到端多轮实录、正式评测报告与 136+ 项回归测试 |

[贡献指南](CONTRIBUTING.md) · [安全说明](SECURITY.md) · [获取帮助](SUPPORT.md) · [行为准则](CODE_OF_CONDUCT.md) · [MIT 许可](LICENSE)
