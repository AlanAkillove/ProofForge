# ProofForge 可执行工具契约（v1 草案）

本文件是[第五版 PRD](proof-reading.md)的配套工程规格，约束 `index_proof`、`check_example`、`trace_step` 与统一证据账本的最小输入输出契约、预算上限及错误码。实现阶段以此为准，变更需同步更新对应单元测试。

---

## 1. 统一错误码与状态分离

所有工具必须把**执行状态**、**计算结果**与**数学结论**分开表达，不得用一个布尔值混为一谈。

| 错误码 | 含义 |
|---|---|
| `INVALID_INPUT` | 输入结构、字段类型或数学对象非法（如缺边、重边、自环、顶点越界、非法有理数） |
| `ANCHOR_MISMATCH` | 分段引文与原文指定字符区间不逐字匹配，或锚点 ID 重复 |
| `STALE_DRAFT` | 请求绑定的 `draft_sha256` 与当前最新稿件摘要不一致 |
| `SCOPE_MISMATCH` | 所引用的证据范围或查询对象与目标断言不匹配 |
| `UNSUPPORTED` | 当前首版不支持的运算、图属性或谓词类型 |
| `OUT_OF_BUDGET` | 预检或执行过程中超出预算上限（节点数、深度、整数位宽、指数、状态数、耗时） |
| `UNDEFINED` | 数学未定义运算（如除零、`0^0` 若未声明约定、负数非整数次幂） |
| `TOOL_UNAVAILABLE` | 宿主缺少该工具或无执行权限 |
| `INCONCLUSIVE` | 工具正常结束但依据不足以确立目标结论（例如未穷尽声明域且未命中反例） |

---

## 2. 统一证据对象与防伪账本

每次工具成功或受控失败调用均返回一个结构化证据记录，并由本地运行时按 `evidence_id` 写入当前会话账本（session ledger），供宿主或审计脚本回查。模型在文本中自行拼写的 `evidence_id` 若无法在账本中回查，一律视为无效。

```json
{
  "schema_version": "1",
  "evidence_id": "ev_20261230_0001",
  "engine_version": "0.2.0-dev",
  "draft_sha256": "<64-hex-sha256-of-utf8-bytes>",
  "source_kind": "user_file",
  "claim_id": "L4",
  "query": {
    "tool": "check_example",
    "primitive": "finite_graph_check",
    "operation": "triangle_cover_and_bridges"
  },
  "input_digest": "<64-hex-sha256-of-canonical-json-input>",
  "domain": {
    "kind": "single_graph",
    "vertices": 6,
    "edges": 7
  },
  "relation": "separates_conditions",
  "execution_status": "ok",
  "error_code": null,
  "coverage": "decisive_witness",
  "checked_count": 1,
  "result": {},
  "witness": []
}
```

### 关键枚举约束
- `source_kind`：
  - `host_raw`：宿主直接从用户消息传入的原始文本（可信度最高）
  - `user_file`：直接读取自用户指定路径的文件（可信度最高）
  - `model_copy`：由模型从对话中转抄传入（仅保证复制稿内部一致，须向读者标明原文未经宿主独立确认）
  - `model_summary`：模型整理或概括文本（仅作解释性材料，**不得冒充用户原稿**）
- `relation`：`supports` | `refutes` | `illustrates` | `separates_conditions` | `unassigned`
  - 必须显式区分工具可直接确立的结构化关系（如“某具体图不满足 `edge_triangle_cover`”）与模型给出的高层语义说明。
- `execution_status`：`ok` | `rejected` | `error`
- `coverage`：`exhaustive` | `decisive_witness` | `partial` | `none`

---

## 3. `index_proof` 契约

### 规则
1. `draft_sha256` 一律针对原始 UTF-8 字节序列计算；任何空白折叠、换行归一化或 LaTeX 清洗仅能作为派生视图，不得覆盖原文字节。
2. `start` / `end` 统一使用 **Unicode 码点索引**，区间为左闭右开 `[start, end)`。
3. 核对 `text[start:end] == quote`；不匹配返回 `ANCHOR_MISMATCH`。
4. 同一草稿内锚点 `id` 不可重复；重复引文必须依靠不同 `(start, end)` 消歧。
5. 草稿变更产生新的 `draft_sha256`；新旧版本中的同名锚点（如两个版本的 `L4`）不自动视为同一数学对象。

### 最小输入示例
```json
{
  "schema_version": "1",
  "source_kind": "user_file",
  "text": "L1 ...\nL2 ...\nL3 ...\nL4 ...",
  "segments": [
    {
      "id": "L4",
      "start": 120,
      "end": 158,
      "quote": "原文中的完整引理"
    }
  ]
}
```

---

## 4. `trace_step` 契约（命题与推导分离的二部图）

### 规则
1. 明确区分**命题/断言节点（`claims`）**与**推导/路线节点（`routes`）**，表达形如 $(A \land B) \lor (C \land D) \Longrightarrow T$ 的 AND/OR 结构。
2. 每条推导（`route`）拥有独立的有效性状态 `inference_status`（`valid` | `invalid` | `unverified`）：即使所有前提 `requires` 均成立，只要 `inference_status == "invalid"`，该路线依然失效。
3. 某条路线的一个前提失效时，仅使该路线失效，不污染同一前提组中的其他独立引理，也不否定其他独立候选路线；目标断言是否仍有有效证明取决于是否存在至少一条完整且有效路线，目标本身的数学真假不受原稿路线失效直接判定。
4. 仅输出可由依赖图结构确定的状态标签：
   - 节点/路线状态：`unreferenced`（不在任何声明的目标依赖路径上）、`alternative_available`（移除后目标仍有其他完整有效路线）、`affected`（位于失效推导或失效前提的下游）、`blocked`（目标当前无任何有效闭合路线）、`unknown`（存在 `unverified` 前提或推导）。
   - **禁止**未经额外数学论证直接输出“某假设在数学上不必要”。

### 最小输入示例
```json
{
  "schema_version": "1",
  "draft_sha256": "<digest>",
  "target": "T_no_bridge",
  "claims": [
    {"id": "P_V", "anchor": "L1", "status": "assumed"},
    {"id": "C_conn", "anchor": "P0", "status": "assumed"},
    {"id": "L2_clique_conn", "anchor": "L2", "status": "valid"},
    {"id": "L3_tri_edge", "anchor": "L3", "status": "valid"},
    {"id": "P_E", "anchor": "L4", "status": "refuted"},
    {"id": "T_no_bridge", "anchor": "Goal", "status": "unverified"}
  ],
  "routes": [
    {"id": "R_L2", "conclusion": "L2_clique_conn", "requires": ["C_conn"], "inference_status": "valid"},
    {"id": "R_L4", "conclusion": "P_E", "requires": ["P_V", "L2_clique_conn"], "inference_status": "invalid"},
    {"id": "R_main", "conclusion": "T_no_bridge", "requires": ["C_conn", "P_E", "L3_tri_edge"], "inference_status": "valid"}
  ]
}
```

---

## 5. `check_example` 契约

### 5.1 全局资源预算（执行前预检 + 执行中守护）

| 资源项 | 首版默认上限 | 超限错误码 |
|---|---|---|
| 单次请求大小 | 64 KiB | `OUT_OF_BUDGET` |
| 结构化表达式节点数 | 256 | `OUT_OF_BUDGET` |
| 表达式嵌套深度 | 24 | `OUT_OF_BUDGET` |
| 整数及中间结果位宽 | 4096 bit | `OUT_OF_BUDGET` |
| 非负整数指数 | 1024 | `OUT_OF_BUDGET` |
| 有限枚举组合数（通用扫描） | 100,000（专用 $K_6$ 枚举 32,768 单独允许） | `OUT_OF_BUDGET` |
| 单次计算墙钟时间 | 2 秒（专用全图枚举单独配置） | `OUT_OF_BUDGET` |
| 返回见证条数 | 最多 10 条 | 截断见证列表但保留精确总计数 |

高开销运算（如幂运算 `pow`、阶乘/组合枚举）必须在**计算之前**依据操作数位宽与指数预估结果规模，不得等内存耗尽后再拦截。

### 5.2 首版原语 1：`finite_graph_check`（阶段 2 优先落地）

支持两类显式结构化对象，均严格校验顶点范围 `0..n-1`、无自环、无重边、类型严格为整数（拒绝 `bool` 混充 `int`）：

1. **双色完全图检查（兼容并扩展既有 `witness.py` / `review_claim.py`）**：
   - `count_monochromatic_triangles`：返回全图同色三角形总数与具体列表（限量）、以及**指定顶点 `vertex` 所在同色三角形数**（支持局部 vs 全局显式分离）；
   - `validate_k6_bound`：保留 $K_6$ 全图下界 1/2/3 校验及 32,768 种染色精确枚举入口。
2. **一般有限简单无向图检查（服务案例 D 及变体）**：
   - 输入：`{"n": 6, "edges": [[0,1], [1,2], [0,2], [3,4], [4,5], [3,5], [2,3]]}`；
   - 支持操作：
     - `is_connected`（返回布尔值与连通分量列表）；
     - `triangle_cover`（分别返回 `all_vertices_in_triangle`、`all_edges_in_triangle`、未覆盖顶点、未覆盖边、三角形列表）；
     - `bridges_and_edge_deletion`（返回所有桥边及指定删边 `delete_edge` 后的连通性与分量）；
     - `cut_vertices_and_vertex_deletion`（返回所有割点及指定删点 `delete_vertex` 后的连通性与分量，支持蝴蝶图理解检查）。

### 5.3 首版原语 2：`eval_exact`（阶段 4 落地，轻量结构化表达式）

不接受 Python 源码字符串，不调用 `eval` 或 `ast.literal_eval`，仅解析白名单结构化 JSON 表达式节点：

- **字面量**：`{"int": 12}`、`{"rat": [19, 20]}`（严格整数分子分母，分母非零，禁止浮点传入）
- **运算白名单**：`add`、`sub`、`mul`、`div`（除零返回 `UNDEFINED`）、`pow`（整数基数或有理数基数配非负整数指数，先做位宽预检）、`floordiv`、`mod`、`divides`、`gcd`、`odd_part`、`abs`、`eq`、`ne`、`lt`、`le`、`gt`、`ge`

案例 C 示例：
```json
{
  "op": "gt",
  "lhs": {"op": "pow", "base": {"rat": [19, 20]}, "exp": 10},
  "rhs": {"rat": [1, 2]}
}
```
返回精确分数 `"6131066257801/10240000000000"`、`result: true`、`coverage: "decisive_witness"`。

### 5.4 暂缓原语：`quantifier_scan`（P2 / 非首版通用化）

因嵌套量词（如 $\forall x \exists y, P(x,y)$）的反驳需要“固定 $x$ 并穷尽所有 $y$”，单一 `exhausted` 布尔值不足以完整表达证据语义，且容易膨胀为难以维护的数学 DSL。首版仅保留确定性的一层有限模式（如验证指定整数子集两两互不整除），**暂不支持任意嵌套量词表达式**。
