# QwenPaw 比赛适配备忘（暂缓）

以下为 2026-12-30 留存的赛事资料。当前开发不安装此 SDK，不做报名、发布或提交，以免比赛节点反过来扭曲核心架构。若重启参赛计划，先核实日期和资格，再从已验证的通用核心分支另开适配分支，仅增加打包、工具注册和宿主测试。比赛要求提交三份可复现案例，建议从[四份验收稿](reading-cases.md)中选取 **案例 D（主定位：多引理 + 形式化偏移 + 哑铃图/跨边变体）+ 案例 A（30 秒入门：局部/全局分离）+ 案例 B（或 D-Research Theta 节选）**，单独记录实测结果。

## 参赛约束

建议选 **Plugin Track · AI for Science / Research tools**。以个人账号报名，提交时选赛道。赛事页的截止时间为 **2027 年 1 月 12 日 23:59，UTC+8**。同一作品只能进入一个赛道。具体要求以[赛事页](https://platform.agentscope.io/qwenpaw-challenge)和[报名及提交入口](https://platform.agentscope.io/qwenpaw-contest)为准。当前未登录提交表单，既有开源项目的参赛资格、包审核时长和表单附件限制应尽早向主办方确认。保留既有仓库基线和本次新增工作的变更记录。

插件赛道需在 [AgentScope 插件市场](https://platform.agentscope.io/plugins)发布可安装插件，在[插件社区](https://platform.agentscope.io/community?tag=plugin)发布介绍，再提交项目链接、社区帖链接与三个可复现案例。每例包含任务、输入、步骤、预期和实际结果。

| 官网页面列出的评分项 | 权重 | 计划给评委的证据 |
|---|---:|---|
| 实用价值 | 35% | 用同一份 AI 原稿（案例 D 哑铃图/跨边变体 + 案例 A）对比原生对话、Native+Python 与插件，展示四元分离（原命题/推导/形式化声明/计算证据）与可保留引理判断 |
| 技术实现与可靠性 | 30% | 展示符合[工具契约](tool-contracts.md)的 `index_proof`（`source_kind` 绑定）、会话证据账本回查、二部 AND/OR `trace_step`、`finite_graph_check`（含删边/删点与加边旧证失效）、预算与统一错误码拒绝样例 |
| 用户体验 | 15% | 干净安装、一次粘贴默认进入 Review、按需展开术语与条件扰动。评委零 Lean 配置即可在 3 分钟内复现核心案例 |
| 创新 | 10% | 切入“AI 生成证明核查与形式化语义忠实度”差异化痛点，演示哑铃图与跨边 `(1,4)` 图区分“前提分离见证”与“原命题反例”，清楚标注已有研究与新增实现 |
| 提交完整性 | 10% | 插件包、版本、依赖、设置、示例和实测结果均指向同一个发布版本 |

## 恢复适配时的检查

[官方插件文档](https://qwenpaw.agentscope.io/docs/plugins/)与[官方仓库的中文 SDK 文档](https://github.com/agentscope-ai/QwenPaw/blob/main/website/public/docs/plugins.zh.md)提供插件清单、工具、技能和检查器说明。当前 Codex 插件清单不能作为 QwenPaw 已安装的证据。先固定实际可安装的 QwenPaw 版本、Python 版本、平台与 SDK，再按该版本模板声明能力。仓库主分支文档可能领先发布包。

- 在隔离环境导出模板，用公开 SDK 的工具接口接入 `index_proof`、`trace_step` 与 `check_example`（优先 `finite_graph_check` 与轻量 `eval_exact`），并确认 QwenPaw 宿主是否支持直接传入用户原始消息（决定 `source_kind` 为 `host_raw` 还是 `model_copy`）。包内自带运行所需代码和参考资料，不能依赖开发者仓库的相对路径。
- 用安装版本的检查器做静态和运行时检查。运行时检查会执行插件代码，只对可信包使用。还要真正发起业务调用，保留安装日志、本地账本记录与对话结果。
- 如当前版本不支持预想的技能随包加载，先用工具说明和对话指引验证最小路径，核对官方支持的分发方式。不要把单独上传 Markdown 当作插件提交完成。
- 使用宿主已有模型，不要求评委另配 DeepSeek 密钥。记录实际测试的模型和配置。对未公开稿件说明宿主模型与日志策略；演示只用自拟且可公开的材料。
