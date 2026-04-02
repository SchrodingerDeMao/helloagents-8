---
name: helloagents-v8-develop
description: 开发实施阶段：以方案 C 已冻结的 tracks、owner matrix、接口级矩阵与 execution-packets 为输入，承接正式执行阶段。Use when 阶段 A/B 已放行、用户明确要求开始实现，或需要按已冻结契约推进阶段 C/D（无原型时对应裁剪后的阶段 B/C）；最终由主代理统一知识库同步与归档。
---

# 开发实施（Develop）

> 阶段标签统一：本文沿用“需要原型时”的命名。无原型场景的阶段别名与状态主源定义统一以 `../references/state.md` 的“统一执行口径（SSOT）”章节为准；此处只保留最小摘要：本文中的“阶段 C / 阶段 D”在无原型场景下应分别理解为“阶段 B / 阶段 C”。

## 目标

- 在不破坏冻结契约的前提下，把方案包转成代码交付。
- 承接正式执行阶段前半段：需要原型时为阶段 C（正式并行开发）；不需要原型时对应裁剪后的阶段 B。
- 承接正式执行阶段收口段：需要原型时为阶段 D（跨角色 UAT、Release Gate 与主代理收口）；不需要原型时对应裁剪后的阶段 C；若 `manifest.md` 显式设置 `@acceptance_mode=CODE_QUALITY_ONLY`，则本阶段按“代码质量验收放行 / 延后线上联调”口径收口，但这只放宽线上联调 / 跨角色 UAT 的当轮实跑证据要求，不豁免 `Release Gate`、`validate_package.py --require-finalized` 与最终放行结论。

## 进入条件

以下条件缺一不可：

- `tracks/integration/fe-be-contract.md` 已冻结。
- `tracks/ui/prototype-delivery.md` 已冻结；若需要高保真原型，则原型源码工程目录与交付物导出目录已存在且可访问，且原型交付物已完成评审。
- `tracks/implementation/owner-matrix.md` 已冻结；若存在 `prototype_frontend`，必须已绑定 `ha_prototype_writer`，且该写入已在 design 阶段完成。
- `tracks/implementation/write-packets.md` 已冻结为索引说明，且 `tracks/implementation/execution-packets/*.md` 已冻结；若存在原型执行包，必须已标注 `consumer_role=ha_prototype_writer` 且状态已完成。
- `tracks/test/test-cases.md` 与 `tracks/test/test-procedure.md` 已冻结。
- 若存在集合页（表格/列表/卡片列表等），已在 `tracks/integration/fe-be-contract.md#列表契约冻结表` 按端别（PC管理端/移动管理端/PC用户端/移动用户端）冻结：展示字段、数据来源、权限可见、状态口径、动作承载方式与可测证据。
- 若存在跨角色业务闭环，`tracks/integration/fe-be-contract.md`、`tracks/test/test-cases.md`、`tracks/test/test-procedure.md` 已冻结闭环矩阵（角色、入口、可见记录、动作、状态回显、通知回显）。
- 若测试或验收依赖临时账号/密码/口令，方案包中已记录可复现证据（账号、角色、口令来源、是否脱敏、复用方式）。
- `../scripts/validate_package.py` 已通过结构与 `stage_gate.start_gate` 校验；兼容别名为顶层 `start_gate`；`--require-finalized` 仅在阶段 D 收口、准备宣称“已完成交付”前执行。

## 执行原则

1. 阶段 C 由主代理签发
   - 先按 `owner-matrix` 明确每个子代理可写文件范围。
   - 再按 `execution-packets/*` 签发具体实现任务。

2. 阶段 C 允许子代理并行
   - `ha_lane_backend` / `ha_writer_backend`：只实现后端职责范围。
   - `ha_lane_frontend` / `ha_writer_frontend`：只实现正式前端职责范围，不承接原型源码工程目录。
   - `ha_prototype_writer`：默认不进入 develop 阶段；其职责应在 design 阶段的阶段 B 完成。
   - 子代理禁止改方案口径、禁止跑测试、禁止碰未授权文件。

3. 阶段 D 由主代理串行收口
   - 合入补丁。
   - 跑构建、测试、回归；若 `@acceptance_mode=CODE_QUALITY_ONLY`，则至少完成编译/类型检查/静态检查/最小必要测试，并把线上联调改为后续补验计划。
   - 阶段 D 的顺序与后置条件统一以 `../SKILL.md` 与 `../references/package.md` 为准；本阶段只执行后三步摘要：先跨角色 UAT，再做 Release Gate，最后按需触发 Blameless Postmortem；不得把 Postmortem 当作“以后再说”的口头动作。
   - 若 `@acceptance_mode=CODE_QUALITY_ONLY`：跨角色 UAT 可在当轮登记为“后置补验”，但必须在 `tracks/acceptance/release-gate.md` 中写清后置原因、补验计划、责任人/触发条件；Release Gate 仍需给出“代码质量放行 / 不放行”的当轮结论，不能整体跳过。
   - 先校对集合页真实界面与冻结契约：按端别核对展示字段、数据来源、权限可见、状态口径与动作承载方式是否与冻结契约一致，且可复测。
   - 先执行跨角色闭环回归：逐角色验证入口、可见记录、处理动作、状态回显、通知/消息回显。
   - 先记录并复核测试账号/密码/口令来源证据，确保后续回归可复现。
   - 先更新 `tracks/acceptance/release-gate.md` 与 `tracks/test/test-procedure.md` 的真实执行结果与证据索引。
   - 每完成一批实现、测试或文档同步后，立即更新 `outputs/task.md` 对应条目，不得等到最终发布门禁一起补。
   - 若因 `tracks/*` 结构变更需要重跑 `harden_package.py`，必须复核 `outputs/task.md` 的既有 checkbox 状态未被回退。
   - 更新 `helloagents/wiki/*` 与 `CHANGELOG`（若涉及接口/契约变化）。

## 推荐顺序

1. 先确认阶段 A 已完成；若需要高保真原型，再确认阶段 B 也已在 design 阶段完成冻结与评审。
2. 先执行一次 `harden_package.py`，让 `outputs/task.md` 按 `prototype-delivery + owner-matrix + 接口级矩阵（backend / frontend / integration，若存在）` 自动裁剪正式 FE/BE 任务；仅在接口矩阵无有效行时回退 `execution-packets`。若仍出现“补齐 owner / execution-packets”阻断项，先回到 tracks 补齐真相源。
3. 进入阶段 C：后端先实现聚合接口或契约缺口。
4. 仍处于阶段 C：前端并行实现页面结构、交互与组件；此时不再并行推进原型落地。
5. 进入阶段 D.1：主代理先跑跨角色 UAT，验证“谁发起 → 谁可见 → 谁处理 → 状态回显 / 消息回显”，并补齐 evidence。
6. 进入阶段 D.2：主代理再补齐 Release Gate，只有门禁闭环后才允许宣称“可交付/可验收”。
7. 进入阶段 D.3：若命中阻断、事故阈值、回退或用户拒收，再补 Blameless Postmortem；未命中时显式标记为 `[-]`。
8. 阶段 D 收口完成后，归档方案包。

## 必做回写

- 代码实现后，主代理要回写：
  - `tracks/acceptance/release-gate.md`
  - `tracks/test/test-procedure.md`
  - `outputs/task.md` 的执行状态
  - `helloagents/wiki/api.md` / `helloagents/CHANGELOG.md`（若接口变化）
  - 必要时的 `helloagents/wiki/memories/*`
- 命中阻断、事故阈值、回退或用户拒收时，必须回写 `Blameless Postmortem` 结论与改进行动，并同步沉淀到 `helloagents/wiki/memories/*` 与 `helloagents/wiki/memories/index.md`。
- `outputs/task.md` 的回写规则是强制项：
  - 只允许手工更新 checkbox 状态与必要短说明；任务结构、编号、Refs 由 `harden_package.py` 维护。
  - 已完成且有代码/文档真相源支撑的实现项，立即标记为 `[√]`。
  - 仍缺测试证据、权限回归、迁移回滚、评分记录等闭环材料的验收/门禁项，保持 `[ ]`。
  - 明确失败的条目标 `[X]`；仅描述条件分支（如“若失败…”“若后续新增…”）的条目标 `[-]`。
  - 不得因为 `release-gate` 尚未通过，就把已完成实现项继续保留为 `[ ]`。
  - 重跑 `harden_package.py` 后，必须确认已完成项未被批量回退为 `[ ]`；若发生回退，视为 harden/技能缺陷，必须先修复再继续推进。

## 禁止项

- 没有对应 `execution-packets/*.md` 就直接让 writer/lane 改代码。
- 使用通用 demo/generic 页面直接冒充正式交付页面，却没有先冻结该页面的专项契约与真实数据来源。
- 前端绕过后端契约自行拼展示口径。
- 对存在单条记录处理动作的集合页，未在契约中明确动作承载方式，或把动作散落到难以发现的位置且缺少可复测证据。
- 仅验证“提交成功”，不验证跨角色是否看得到记录、是否能处理、是否有状态与消息回显。
- 只记录用户名，不记录密码/口令来源或复用方式。
- 子代理私下协商或彼此直接接力。
- 未经主代理收口就宣称“已完成”。
- 仅因 `release-gate` 未通过，就拒绝更新 `outputs/task.md` 中已完成实现项的状态。
- 仅凭 `outputs/task.md` 的勾选结果，就宣称“已完成交付”；交付门禁只能以 `tracks/acceptance/release-gate.md` + `validate_package.py --require-finalized` 为准。
- 仅凭“代码已提交”就把缺少证据的验收/门禁项标记为 `[√]`。

## 完成定义

- 阶段 C 已完成：代码已按对应 `execution-packets/*.md` 落地。
- 阶段 D 已完成：主代理已完成测试、回归与 release gate 更新。
- 知识库已同步。
- 方案包状态已可归档。
