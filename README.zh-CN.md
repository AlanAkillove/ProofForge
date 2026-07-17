# ProofForge

面向 Codex 的可审计 AI4Math 工作流插件。

ProofForge 是一套用于 AI 辅助数学研究的 Codex skills / plugin。它不把语言模型当作正确性来源，而是把数学研究过程转化为可版本化、可审计、可复现的 artifacts：问题合同、证伪报告、证明路线、Proof DAG、引理证书、Lean trace、审计报告和发布包。

English documentation: [README.md](README.md)

## 为什么叫 ProofForge？

Forge 有“锻造”之意。本项目的目标不是让 AI 一次性产出“看起来像证明”的文本，而是把候选思路、计算证据、形式化陈述和审计结果一步步锻造成可检查的数学证据。

## 工作流

```text
specify -> literature -> falsify -> explore -> select
-> Proof DAG -> prove node -> formalize statement -> formalize DAG
-> fidelity audit -> Lean audit -> manuscript -> release audit
```

## 功能

- 14 个 Codex skills，覆盖 AI4Math 研究闭环。
- artifact JSON Schemas，用于检查问题合同、证伪报告、Proof DAG、Lean trace 和审计报告等。
- CI 可运行的验证脚本。
- 可 `lake build` 的 Lean/Lake 示例项目。
- Ramsey `R(3,3) <= 6` 的有限枚举证伪示例。
- MIT 许可的 Codex plugin manifest。

## 安装

如果你正在使用 Codex，最简单的方式是直接让 Codex 从 GitHub 安装：

```text
Install the Codex plugin from https://github.com/AlanAkillove/ProofForge
```

如果你希望 Codex 先检查仓库再安装，可以使用：

```text
Please review https://github.com/AlanAkillove/ProofForge and install it as a local Codex plugin if it is valid.
```

安装后，请开启一个新的 Codex 任务，以便新 skills 被加载。

## 快速开始

```powershell
py -3.10 -m pip install -r requirements-dev.txt
py -3.10 scripts\validate_skills.py skills
py -3.10 scripts\validate_artifacts.py examples
py -3.10 scripts\validate_plugin_manifest.py .codex-plugin\plugin.json
```

构建 Lean 示例：

```powershell
cd examples\even-square\lean
lake build
```

运行 Ramsey 枚举：

```powershell
py -3.10 examples\ramsey-r33\experiments\enumerate_colorings.py
```

## 示例

- `examples/even-square`：完整发布包 smoke test，包含可构建的 Lean/Lake fixture。
- `examples/ramsey-r33`：部分组合数学示例，包含对 `2^15` 个边二染色的精确枚举和 Proof DAG。
- `examples/lean-bad`：故意保留的坏 Lean 示例，用于测试 `sorry` / `axiom` 检出。

## 贡献

欢迎贡献。请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 变更日志

见 [CHANGELOG.md](CHANGELOG.md)。

## 行为准则

本项目遵循 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。

## 安全

安全问题请参见 [SECURITY.md](SECURITY.md)。

## 许可证

MIT。见 [LICENSE](LICENSE)。
