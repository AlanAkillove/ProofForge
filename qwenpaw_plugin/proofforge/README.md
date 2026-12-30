# ProofForge · QwenPaw Plugin（AI 数学证明核查与精读）

> 把 AI 给你的数学证明或 Lean 声明贴进来。分清 **原始命题 | 证明推导 | 形式化声明 | 计算证据**，用确定性工具与工作区防伪账本核查每一步，零 Lean 配置、零外部 API 密钥即可开箱复现。

- **Plugin ID**：`proofforge`
- **Version**：`0.2.0`
- **SDK**：QwenPaw Public SDK `>= 1.0.0`（已在 `qwenpaw==2.3.1.post1` / SDK `1.2.0` 上通过 `qwenpaw.plugins.check --runtime` 与 `PluginTestHost` 完整加载、调用、重载与卸载实测）
- **Python 依赖**：无外部第三方依赖（纯 Python 标准库 + 自包含 `core/` 模块，不依赖开发者仓库路径）

---

## 安装与验证

```bash
# 本地目录安装
qwenpaw plugin install ./qwenpaw_plugin/proofforge

# 查看已安装插件信息
qwenpaw plugin list
qwenpaw plugin info proofforge

# 官方 SDK 静态与运行时检查
python -m qwenpaw.plugins.check ./qwenpaw_plugin/proofforge
python -m qwenpaw.plugins.check ./qwenpaw_plugin/proofforge --runtime
```

---

## 注册工具清单（5 个确定性工具）

| 工具名 | 能力与契约 |
|---|---|
| `proofforge_index_proof` | 按原始 UTF-8 字节计算 `draft_sha256`，以 Unicode 码点左闭右开区间校验逐字引用，分级记录 `source_kind`（`host_raw` / `user_file` / `model_copy` / `model_summary`） |
| `proofforge_check_graph` | 有限图确定性核验：① 双色完全图指定顶点局部 vs 全图同色三角形计数与 $K_6$ 32,768 全枚举；② 一般简单无向图连通性、点/边三角形覆盖、桥与删边、割点与删点 |
| `proofforge_eval_exact` | 结构化 JSON 精确整数/有理数（`Fraction`）求值，带执行前位宽（4096 bit）/指数（1024）/AST 节点（256）/深度（24）预算守护，禁止 `eval` 与浮点 |
| `proofforge_trace_step` | 命题 + 推导（AND/OR）二部依赖图分析，独立 `inference_status`、环路检测、下游失效传播而不污染独立成立引理，输出 `unreferenced` / `alternative_available` / `affected` / `blocked` / `reusable_claims` |
| `proofforge_verify_evidence` | 在当前工作区持久化证据账本（`evidence_ledger.json`）中回查 `evidence_id`，拦截伪造 ID、改稿/加边旧证失效（`STALE_DRAFT`）与作用域越界（`SCOPE_MISMATCH`） |

---

## 三个可复现案例（适用于 QwenPaw 比赛与评委验收）

### 案例 1（案例 D）：多引理与形式化偏移——哑铃图反例 vs 加跨边 `(1,4)` 失效与前提分离
- **任务与输入**：检验“$n \ge 4$ 有限简单连通图若每个顶点属于一个三角形则无桥”与加强前提 `hedge`（每条边属于三角形）。先对 6 顶点哑铃图 `edges=[[0,1],[1,2],[0,2],[3,4],[4,5],[3,5],[2,3]]` 调用 `proofforge_check_graph(operation="triangle_cover_and_bridges", delete_edge=[2,3])`，再加跨边 `[1,4]` 重算，并调用 `proofforge_verify_evidence` 核查旧 `evidence_id`。
- **预期与实测结果**：
  1. 哑铃图返回 `all_vertices_in_triangle=true`、`all_edges_in_triangle=false`、`bridges=[[2,3]]`、`relation="refutes"`；
  2. 加边 `[1,4]` 后生成新 `input_digest`，返回 `all_edges_in_triangle=false`（未覆盖边 `[[1,4],[2,3]]`）、`bridges=[]`、`relation="separates_conditions"`（前提分离但不再反驳原结论）；
  3. 用新 `input_digest` 回查旧 `evidence_id` 返回 `valid=false, error_code="STALE_DRAFT"`；
  4. 调用 `proofforge_trace_step` 确认 `L4` 失效仅阻断目标路线，`L3` 与 `L2` 仍列于 `reusable_claims`。

### 案例 2（案例 A）：$K_6$ 局部反例 vs 全图枚举
- **任务与输入**：对 6 顶点星形染色（顶点 0 出边全红 0，其余全蓝 1）调用 `proofforge_check_graph(operation="count_monochromatic_triangles", n=6, vertex=0, coloring=...)`，再对下界 2 调用 `validate_k6_bound(min_count=2, enumerate=true)`。
- **预期与实测结果**：
  1. 顶点 0 局部同色三角形数 = `0`（反驳局部断言 S2），全图同色三角形数 = `10`；
  2. 若尝试用该局部记录去验证 `expected_domain_kind="k6_all_colorings"`，`proofforge_verify_evidence` 返回 `valid=false, error_code="SCOPE_MISMATCH"`；
  3. 全枚举核验 `32,768` 种染色，`min_monochromatic_triangles_observed=2`、`histogram["2"]=1760`、`bound_holds=true`。

### 案例 3（案例 B/C）：精确有理数比较、整除子集与前置预算保护
- **任务与输入**：调用 `proofforge_eval_exact` 验证 $(19/20)^{10} > 1/2$、验证 `{6,7,8,9,10,11}` 两两互不整除，以及测试超大指数 `2^10000` 拒绝。
- **预期与实测结果**：
  1. 返回精确分数 `"6131066257801/10240000000000"`、`output.value=true`；
  2. `{6,7,8,9,10,11}` 返回 `true`（`divisible_pair_count=0`），`{2,3,4,5}` 返回 `false`（`divisible_pairs=[[2,4]]`）；
  3. `2^10000` 在计算前被拦截，返回 `execution_status="rejected", error_code="OUT_OF_BUDGET"`。
