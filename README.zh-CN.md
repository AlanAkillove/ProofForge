<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/forge-dark.svg">
  <img src="assets/forge-light.svg" alt="ProofForge · K6" width="100%">
</picture>

# ProofForge

**审阅数学命题的改动，追踪需要复查的证明节点，核对支撑结论的证据。** Python 工具可离线运行，配套的 Codex 插件提供 14 个研究技能。

[English](README.md) · [版本审阅](docs/revision-review.md) · [Lean 检查](docs/lean-audit.md) · [评测数据](evaluation/results.json)

## 把「至少两个」改成「至少三个」，结论还成立吗？

给六个顶点的完全图 K₆ 的每条边涂上红色或蓝色。无论如何涂色，是否都能找到至少**两个**单色三角形？如果要求至少**三个**呢？

页眉就是第二个命题的一个反例。实线和虚线代表两种颜色。图中只有两个单色三角形，它们共用中间那条竖直的实线边。

在已审阅的仓库根目录运行下列命令。建议使用放在仓库外的 Python 3.10+ 虚拟环境。此示例不需要模型密钥、GPU 或 Lean。

~~~sh
python -m pip install -r requirements-dev.txt
python scripts/review_claim.py --target demo/targets/k6-2.json --project demo/submissions/k6-2 --node T0 --recompute
~~~

程序遍历 32,768 种带标号着色，得到的单色三角形数量最小值为 **2**。将命令中两处 `k6-2` 同时换成 `k6-3`，程序会返回一份着色。独立检查器确认反例有效后，命令以退出码 1 表示命题被反驳。

|审阅者固定的目标|提交的结论|结果|
|---|---|---|
|至少 2 个|至少 2 个|PASS，穷举成立|
|至少 3 个|至少 3 个|FAIL，共找到 1,760 种反例着色|
|至少 1 个|至少 2 个|MISMATCH，题目已改变，本次未判定新命题的真假|

[复现三种情形](docs/claim-review.md) · [查看候选着色](tests/candidate.json)

## 一份证据改动后，哪些证明需要重看？

假设在你审阅证明之后，助手替换了枚举结果文件。数学命题可能依然成立，原先审阅过的证据却已经改变。ProofForge 将候选材料与审阅者提供的独立基线比对，沿依赖关系查找需要复查的节点。

在[版本审阅示例](docs/revision-review.md)中，文件变化影响计算节点 **C1** 和主定理 **T0**。另外两条引理和一个独立分支无需重查。报告同时给出影响路径 `C1 → T0` 和数学重算结果。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/flow-zh-dark.svg">
  <img src="assets/flow-zh-light.svg" alt="版本审阅和独立 Lean 审查的流程" width="100%">
</picture>

当前支持单张节点 ID 稳定的 JSON 证明图。程序按声明的依赖追踪影响，文字与结构化目标的对应关系仍需人确认。即使计算通过，改写后的陈述也可能需要复审。

## 离线评测衡量什么？

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/review-dark.svg">
  <img src="assets/review-light.svg" alt="55 → 15" width="100%">
</picture>

在一张五节点证明图的 **12 组人工构造改稿样本**中，只要文件变化就整图复查，累计会标记 55 个节点次。沿依赖传播标记了 15 个节点次，与预设集合一致，漏报和多报均为 0。这里统计复查范围，不能据此推算节省的工时或模型准确率。

|检查层次|12 组改稿的结果|
|---|---|
|Schema 与证明图结构|12 组结构均合法|
|重算前的目标与证据检查|5 组失败，7 组未决|
|加入有限重算|3 组通过，5 组失败，4 组未决|

[评测程序](evaluation/run.py)还单独检查 6 组阈值样本。这些样本来自同一个图论问题，供回归测试使用。

~~~sh
python evaluation/run.py
python -m unittest discover -s tests
~~~

## 检查 Lean 证明依赖

[Lean 审查工具](docs/lean-audit.md)在临时目录中使用 Lean 4.32.0 构建两个经过审阅的样例，核对定理类型，并检查传递依赖的公理。

|声明|Lake 构建|实际公理依赖|判定|
|---|---|---|---|
|`even_square`|通过|`propext`|PASS|
|`bad_release_theorem`|通过|`sorryAx`|FAIL|
|`suspicious_theorem`|通过|`magic`|FAIL|

~~~sh
python scripts/audit_lean.py --fixture even-square
~~~

Lean 和 Lake 能执行代码，请只运行可信项目。临时目录用于干净构建，不提供安全沙箱。这里的 Lean 示例与 K₆ 枚举相互独立。

## 在 Codex 中使用

[14 个技能](docs/mvp-usage.md)涵盖问题约定、证伪、证明规划、形式化与审阅。Codex 负责选择工具。也可以直接通过 Python 或 CI 运行检查。

若 Codex CLI 支持本地插件市场，在干净的仓库根目录运行以下命令。打包目录中不要放密钥、虚拟环境和私人资料。

~~~sh
codex plugin marketplace add .
codex plugin add proof-forge@proofforge-local
~~~

安装后开启新任务，请 Codex 使用 `$build-proof-dag` 检查 Ramsey 示例。在脚本运行环境中安装 Python 依赖。Lean 按需单独安装。

## 能力边界与项目资料

自动计数仅支持 K₆ 的阈值 1、2、3。Lean 审查仅覆盖随仓库提供的样例。证据不足时可返回 UNKNOWN。缺少独立批准时，严格发布审查不会放行。

[贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md) · [支持](SUPPORT.md) · [行为准则](CODE_OF_CONDUCT.md) · [变更日志](CHANGELOG.md) · [MIT 许可证](LICENSE)
