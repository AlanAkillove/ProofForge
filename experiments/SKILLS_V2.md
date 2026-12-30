# 第三轮实验设计

## 首轮实测

[逐题成绩与配对比较](SKILLS_RESULTS.md) 来自提交 `c147622`。使用修正后的 24 道题，每种条件独立请求一次，共 120 份响应，消耗 185,272 个 token。所有响应按原评分键复核，未事后改分。下列判断仅适用于这批开发题。

- V2 全对 23/24，V1 全对 19/24。同题比较新增四题，无退步。具体为两次避免误拒（matrix-degree-b、revision-matrix-b），一次原因标签与评分键一致（lean-premise-b），一次在预算内交付（lists-greedy-a）。V2 总用量比 V1 少 3,282 个 token，约 8.0%。
- 无指导组全对 21/24。V2 的两题增量来自 lean-premise-b 的原因标签和 revision-matrix-b 的误拒。V2 输出少 2,851 个 token，但输入增加 9,464 个，总用量高约 21.3%。不能声称加载技能一定节省 token。
- V2 核心组在 lists-greedy-a 和 revision-matrix-b 截断，移除 Methods 组在 revision-matrix-b 截断。除此之外，两组每题的全对状态均与 V2 一致。暂时保留可选方法和专项材料，优先复测这两题及配对稿件，另外增加未用于调试的样本。
- 五组都把 union-extremal-b 的第一处问题定位到第 4 步，独立核算也正确，但都选择了 choice，评分键为 hypothesis。现有标签没有直接表示“极大与最大混淆”的选项。下一版应先修订选项，再开新批次。只靠选择题无法确定模型在文字解释中会给出怎样的推理。

各组都没有误收错误稿。该指标目前缺少区分度。应补充隐蔽的错误稿和新题材，而非根据本轮成绩断定模型能可靠发现所有问题。实验未测试其余五个技能、自动选择或实际工具调用。

## 实验范围

研究问题是新版技能文本能否改善证明审查，以及其中的方法建议和专项材料分别贡献了什么。实验固定使用修正后的 24 道 [review-dev 开发题](REVIEW.md)，所有组使用相同题面和格式要求。上轮的 22 题复核数据不并入本轮。

| 条件 | 实际提供的材料 |
|---|---|
| baseline | 题面与统一的回答要求 |
| v1 | 旧版对应的 SKILL.md，Lean 语义题另附旧核对清单 |
| v2-core | 新版对应的 SKILL.md |
| v2 | 新版对应的 SKILL.md 加一份专项参考 |
| v2-no-methods | 从 v2 中删除 Methods 小节，保留专项参考 |

[加载器](skill_profiles.py) 按题材指定技能。Lean 题使用 audit-formalization 的 meaning，版本题使用 review-research 的 publication，其余使用 review-research 的 argument。旧版使用 audit-formalization-fidelity 或 audit-math-release，后者原本偏向发布审查，不能据此推断其他旧技能的效果。请求不会递归读取外链，不运行脚本，也不读取金标准。各条件均标明该任务不能使用外部工具。

## 运行与复核

~~~sh
python -m experiments.runner --suite skills-dev --model deepseek-flash --thinking enabled --max-tokens 4096
~~~

默认生成 120 份离线任务。检查 manifest.json 中的请求正文后，如需真实测试，显式设置 --live 和 --max-calls。完整批次返回后，用 `python -m experiments.compare --skills BATCH report.md` 在相同代码版本上逐题核对。更换文件或模型设置会改变批次指纹，不要把不同批次直接拼接。

## 分析约定

主比较为 v2 与 v1 同题全对率之差，同时报告新增、退步、错误接受、错误拒绝、截断和 token。将首错位置与原因分开，保留类别歧义供复核。v2 相对 v2-core 估计专项参考的增量，v2 相对 v2-no-methods 估计显式方法建议的增量。参考材料本身也包含建议，因此删除小节不能解释为完全没有指导。

这些题已用于开发。每组只采样一次，结果只用于发现失败模式。该设计只测两项技能的文本效果。模型没有自行选择入口，不能由此判断 7 个入口是否优于 5 个或 10 个。下一步需要另备任务，将工具权限、材料与模型配置保持一致，分别检查未点名时选用的技能、越权推进、工具调用和交付物。
