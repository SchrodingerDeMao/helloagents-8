# `@requirement_score` 评分口径（HelloAgents v9）

> 目的：把“是否允许进入 Phase E+（启用实现模块）”变成**可复核**结论，而不是拍脑袋填 9。  
> 适用范围：仅用于 v9 的阶段门禁（`advance_phase.py`）；不是“交付完成度”评分。

## 0. 重要澄清（避免误用）

- `@requirement_score` 是 **开工门禁分**：回答“SSOT 是否足够冻结到可以开始启用实现模块”。  
- `@requirement_score>=9` 不代表“已实现/已验收/可上线”，它只代表“可以进入 Phase E+ 开始做实现模块台账”。

## 1. 评分输入（真相源）

评分时只允许基于方案包内 SSOT 四层（顺序固定）：

1) `tracks/product/requirement-source.md`  
2) `tracks/product/prd.md`  
3) `tracks/data/schema-baseline.md`  
4) `tracks/data/interaction-model.md`

> 若 SSOT 引用链不满足（例如 PRD 未引用 requirement-source），则 **直接判定 < 9**，优先补齐引用链再评分。

## 2. Scorecard v1（总分 10，机械化计分）

评分维度与分值（总分 10）：

### A. SSOT 完整性（4 分）

- A1（1 分）：四层文件都存在，且引用链满足 v9 校验要求（见 `validate_package.py` 的错误提示）。  
- A2（1 分）：`requirement-source` 含“一句话目标 + 范围内/外（至少各 2 条）+ 关键名词定义”。  
- A3（1 分）：`schema-baseline` 明确主要实体/字段（至少覆盖：主对象、关键状态字段、关键关联）。  
- A4（1 分）：`interaction-model` 给出可执行级的业务流转（伪代码/状态迁移/事务边界/幂等策略至少命中 2 项）。

### B. 可验收性（3 分）

- B1（1 分）：PRD 中存在明确验收标准（可测试、可证伪），不少于 6 条。  
- B2（1 分）：至少 2 类负向/边界用例（如权限/校验失败/并发重复/外部失败）。  
- B3（1 分）：定义证据类型（至少 2 类：截图/日志/请求响应/对账数据/回归步骤）。

### C. 可执行性与风险控制（2 分）

- C1（1 分）：列出未决项（open questions）≥2 条，并标注需要谁确认/需要什么证据。  
- C2（1 分）：列出风险 ≥3 条，且每条有对应缓解措施（或回滚策略）。

### D. 可追溯性（1 分）

- D1（1 分）：SSOT 中有可追溯锚点（例如来源文档引用、术语表、或 `traceId` 生成规则/映射说明）。

## 3. 评分阈值解释（如何判定是否可进入 Phase E）

- **>=9（允许进入 E）**：SSOT 够“冻结口径”，即使实现细节未定，也不会迫使下游模块反向猜字段/猜状态/猜流程。  
- **7~8（建议先补齐再进入 E）**：通常是验收/风险/可追溯不足，容易导致实现期反复返工。  
- **<=6（禁止进入 E）**：SSOT 结构或关键内容缺失，继续推进只会制造更大不确定性。

## 4. 评分写回与推进（最小动作）

1) 在方案包 `manifest.md` 写入/更新：`> **@requirement_score:** <score>`  
2) 推进阶段（示例进入 E 并启用前后端实现模块）：

```bash
python "<path-to-skill>/scripts/advance_phase.py" <package> --path "<project-root>" --to E --score 9 --enable frontend/static,backend/implementation
```

> 注：Phase E 不允许启用对接/测试模块；对接/测试由 Phase G/H 门禁自动启用。

