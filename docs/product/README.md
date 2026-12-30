# ProofForge 开发交接与作品集计划

**当前阶段为第五稿定稿，下一项工作是阶段 1（A + D 核心交互验证与开发集基线）。** 从[第五版 PRD](proof-reading.md)与[可执行工具契约](tool-contracts.md)读起，再看[四份验收稿](reading-cases.md)和[调研依据](research.md)。本目录是下一版的开发计划，仓库首页描述已交付的版本。

个人作品集要展示一个可以亲手验证的判断：在 AI4Math 越来越容易生成证明与 Lean 代码的趋势下，ProofForge 始终把**原始命题、证明推导、形式化声明、计算证据**四类对象分开并追踪其对应关系，让读者能迅速看清一份 AI 证明哪些能信、哪步断了、形式化有没有证偏、哪些引理还能复用。让访客从一个具体问题进入项目，沿着回答找到实现、测试和失败记录。

## 云端从这里开始

使用新检出的仓库和 Python 3.11+，在 Linux 服务器上从仓库根目录执行以下命令建立开发分支与基线：

~~~bash
git fetch origin
git switch -c feat/proof-reading --no-track origin/design/product-v0.2
git rev-parse HEAD
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python scripts/validate_skills.py plugin/skills
python scripts/validate_plugin_manifest.py .codex-plugin/plugin.json
python -m unittest discover -s tests
~~~

首次创建分支后，续作时直接切回该分支。记录基线提交、测试失败和跳过原因。若本机已安装 Lean 4.32.0（`elan` / `lake`），可同时运行 `python scripts/audit_lean.py --fixture even-square` 与 `--fixture lean-bad` 验证形式化审计基线。日常开发先用隔离的 6–8 题开发集，不触碰正式 16 题评测集。

### 首个开发迭代的最小闭环（MVP 验收路径）

在开发通用精确计算、其他宿主或视觉美术之前，首个开发迭代只要求稳定跑通以下一条核心用户路径（配合案例 A 验证局部/全局分离）：

1. 用户粘贴[案例 D](reading-cases.md#d引理很多术语很重而且声称-lean-过了到底证了什么)；
2. 插件默认进入 Review 模式，准确定位断裂点 `L4`，明确保留 `L3` 与 `L2`（在团复形定义说明下保留 `L1`）；
3. 插件指出 Lean 签名 `hedge` 在原题域内加强了前提、同时省去了有限性与 $n\ge 4$ 限制，并明确标示“仅有签名、编译与公理状态未核验”；
4. 用户要求反例，模型构造 6 顶点哑铃图，`finite_graph_check` 确定性核验并写入可回查的证据账本；
5. 用户要求给哑铃图增加跨边 `(1,4)`；
6. 工具以新 `input_digest` 重算，旧反例记录自动标为失效；
7. 插件解释为何 `hedge` 仍不成立（前提分离见证），但全图已无桥（不再反驳原结论）；
8. 用户要求展开术语，插件做条件保真重述（不丢失“连通简单图”“边 vs 顶点”条件）。

### 可直接交给开发助手的首个任务

> 阅读本页、[第五版 PRD](proof-reading.md)、[工具契约](tool-contracts.md)和[四份验收稿](reading-cases.md)。按阶段 1→2 顺序推进：先在纯 Skill 层把 Review 默认模式、四元分离与术语条件保真协议落地到现有审稿入口（保持七项技能路由兼容）并建立 6–8 题隔离开发集；再严格按[工具契约](tool-contracts.md)先写单元测试后实现 `index_proof`（含 `source_kind` 与 UTF-8/码点偏移）、本地证据账本（含统一错误码与 `evidence_id` 回查）及 `finite_graph_check`（支持双色完全图局部/全图计数、一般有限图连通性、点/边三角形覆盖、删边与删点，同时保留 `scripts/witness.py` 与 `scripts/review_claim.py` 原有行为）。严禁实现 P2 非目标（通用嵌套量词 DSL、自动提 DAG、任意 Lean 构建）。提交前运行基线检查并报告变更、复现命令、实际结果与未验证项。

## 实施顺序与验收（A + D 前置，评测前移）

| 阶段 | 主要交付 | 进入下一阶段的退出条件 |
|---|---|---|
| **1 · 核心交互验证** | 落地修订后的 A/D 验收稿、Review 默认纯 Skill 原型、建立隔离的 6–8 题开发基线 | 实测模型在纯 Skill 下能稳定分开原命题、原稿推导、形式化声明与证据边界，不把仅有 Lean 签名当成已编译通过 |
| **2 · 最小工具闭环** | 实现 `index_proof`（含 `source_kind`）、统一证据账本与错误码、`finite_graph_check`（覆盖双色图局部/全图 + 一般图三角形覆盖、删边与删点） | A 和 D 在 Codex 干净安装下实测通过：调用真实工具、支持追问与加边改稿、旧证据自动失效、非法输入与越权范围均被拒绝 |
| **3 · 研究场景验证** | 实现命题/推导二部结构的最小 AND/OR `trace_step`、落地 `D-Research`（[Theta 节选](../../experiments/THETA_PAIR.md)）与 D 跨边变体；运行开发集早期对照 | 能正确传播路线失效而不污染独立成立的引理（L3 / Theta 分类定理），能区分 `unreferenced` / `alternative_available` / `blocked`；产出早期对照与失败样例 |
| **4 · 泛化与评测** | 实现轻量结构化 JSON `eval_exact`（含前置位宽/指数预算）、验收 B/C；执行正式 16 题多维标注集 × **四组对照**（Native / Skill-only / **Native + Python** / Skill + ProofForge）与 4–6 人交叉读者观察 | 分项公布定位率、误拒率、语义偏移识别率、越界率、旧证据误用率与读者盲信观察；区分开发集、正式集与历史实验 |
| **5 · 适配与发布** | 核实第二宿主（dsh / QwenPaw 等）的技能发现、原文传入与工具权限，整理双语首页、安装指南、图示与版本说明 | 干净环境可复现案例 D 与 A，能力声明与实测完全一致；对不支持或未验证宿主明确标示阻塞点 |

每阶段独立提交。每次实测记录提交号、操作系统、宿主版本、模型、权限、`source_kind`、输入、实际输出、工具账本调用和失败项。保留匿名化后的公开示例，不提交密钥、私人稿件或完整会话日志。

## 仓库边界

- [现有技能](../../plugin/skills/)与 [Codex 清单](../../.codex-plugin/plugin.json)是首个集成点。[路由测试](../../tests/test_skills_v2.py)目前约束七项技能。先在 `review-research` 与 `audit-formalization` 验证精读与语义对照交互；若独立入口更容易发现，一并更新路由、清单关联项、数量测试与迁移说明，保留旧调用路径。
- 从[全图检查](../../scripts/review_claim.py)和[见证检查器](../../scripts/witness.py)演进出 `finite_graph_check`，分别测试工具的数学行为和宿主的调用行为。安装后在仓库以外运行一次，排除对开发目录的依赖。
- 保持旧版 `skills/` 辅助脚本、`scripts/audit_lean.py` 固定 fixture 与 `experiments/fixtures/rc2/` 冻结材料可复用。历史对照结论只对应当时版本；新实验独立记录，不覆盖旧报告。
- 功能与发布分开。实现阶段在 CHANGELOG 中记录未发布改动，准备候选版本时核对版本号、安装包与测试提交。设计分支不打发布标签。

## 作品集呈现

1. **首页第一屏（产品定位：案例 D）**：直接亮出四元分离框架（`原始命题 | 证明推导 | 形式化声明 | 计算证据`），用**案例 D** 展示“四个引理、术语很重、贴着 Lean 4 签名——但原命题为假、前提被悄悄加强且编译未核验”。并排呈现“命题/推导二部依赖图（L4 断裂、L3 独立保留）”与“6 顶点最小哑铃图 vs 加边 `(1,4)` 后前提分离但无桥”的对照，一眼确立 AI4Math 研究核查辨识度。
2. **第二屏（30 秒快速上手：案例 A）**：紧邻第一屏提供极低门槛入门——用 $K_6$ 星形染色展示“结论成立，第二步却错了；局部计数 0 ≠ 全图计数 10”，附可复制输入、最短安装路径和复现命令。
3. **第三屏（研究深度：Theta 节选 `D-Research` + 四组对照）**：展示从真实 Lean 4 组合数学项目节选的多模块桥接审计，以及包含 `Native + Python` 基线的四组对照结果、一次工具拒绝/旧证据失效记录与读者盲信观察。保留原有七项技能、Lean 审计和研究历史的入口。

视觉重构排在阶段 2–3 真实交互稳定之后，先在无色线稿上验证信息层级，再统一数学旁注、公式、图例和中英文排版。

[第一版跨稿设计](revision-concept.md)和[早期视觉脚本](showcase.md)只作历史参考。[QwenPaw 比赛备忘](qwenpaw.md)单独保留，待决定参赛时再另开适配分支。
