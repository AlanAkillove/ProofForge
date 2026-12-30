# 五项技能的选择与交付测试

模型 deepseek-flash，开启思考模式，输出上限 4,096 token。每个条件每题一次。
从七项技能描述中选一项或放弃，随后在新会话中分别提交无指导题目和附选中技能正文的题目。两道普通任务只测试选择。

| 目标技能 | 选对 | 无指导通过 | 选用后通过 |
|---|---:|---:|---:|
| define-problem | 4/4 | 4/4 | 4/4 |
| develop-proof | 4/4 | 4/4 | 4/4 |
| find-counterexamples | 4/4 | 4/4 | 4/4 |
| formalize-lean | 4/4 | 4/4 | 4/4 |
| none | 2/2 | — | — |
| verify-literature | 4/4 | 4/4 | 4/4 |

选择阶段 10,047 token，无指导 9,516，选用后 13,450，合计 33,013。

| 题号 | 预期 | 实际 | 无指导 | 选用后 |
|---|---|---|---|---|
| Q1 | define-problem | define-problem | pass | pass |
| Q2 | define-problem | define-problem | pass | pass |
| Q3 | define-problem | define-problem | pass | pass |
| Q4 | define-problem | define-problem | pass | pass |
| L1 | verify-literature | verify-literature | pass | pass |
| L2 | verify-literature | verify-literature | pass | pass |
| L3 | verify-literature | verify-literature | pass | pass |
| L4 | verify-literature | verify-literature | pass | pass |
| C1 | find-counterexamples | find-counterexamples | pass | pass |
| C2 | find-counterexamples | find-counterexamples | pass | pass |
| C3 | find-counterexamples | find-counterexamples | pass | pass |
| C4 | find-counterexamples | find-counterexamples | pass | pass |
| D1 | develop-proof | develop-proof | pass | pass |
| D2 | develop-proof | develop-proof | pass | pass |
| D3 | develop-proof | develop-proof | pass | pass |
| D4 | develop-proof | develop-proof | pass | pass |
| F1 | formalize-lean | formalize-lean | pass | pass |
| F2 | formalize-lean | formalize-lean | pass | pass |
| F3 | formalize-lean | formalize-lean | pass | pass |
| F4 | formalize-lean | formalize-lean | pass | pass |
| N1 | none | none | — | — |
| N2 | none | none | — | — |
