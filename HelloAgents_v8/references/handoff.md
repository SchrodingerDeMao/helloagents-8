# 统一交接协议（HelloAgents_v8）

> 目的：把“谁把什么交给谁、需要满足什么门禁、失败回流到哪里”标准化，避免多代理并行时口径漂移、职责越界与写冲突。

## 内容一览

- 0. 总则（强制）
- 1. 正式三种包协议（packet layer）
  - 1.1 共用包头（所有包必须包含）
  - 1.2 `scope_packet`
  - 1.3 `review_packet`
  - 1.4 `write_packet`
- 2. 交接事件清单（最小覆盖集）
  - HOF-01：memory-layer -> `default`
  - HOF-02：`default` -> explorer/docs/product/ui
  - HOF-03：`default` -> reviewer/test/prototype-review
  - HOF-04：`default` -> writer/lane backend
  - HOF-05：`default` -> writer/lane frontend
  - HOF-06：`default` -> prototype writer
  - HOF-07：sub-agent -> `default`（统一回传）
  - HOF-08：`default` -> phase gate / release
- 3. 与 Context Pack v1 的关系
- 4. 最小示例

## 0. 总则（强制）

1. 所有交接都必须基于 `Context Pack v1`（见 `memory-protocol.md`）。
2. 所有交接都必须带证据锚点，允许使用文件路径、章节锚点、日志片段、测试回执、配置来源。
3. 事实性信息若没有证据锚点，必须进入 `open_questions`，不得写入 `facts/contracts/decisions`。
4. 子代理输出模板必须遵循各角色运行时配置中的输出约束（如 `../../helloagents-v8-codex-adapter/examples/agents/*.toml`），并至少包含 `结论 / 证据 / 缺失或未确认`。
5. 子代理之间不得直接自由交接；任何跨角色继续处理，都必须先回到 `default`，由主代理重新封装为正式包再下发。
6. `default` 是唯一的调度中心 + 裁决中心；`ha_explorer_*` 只负责范围收敛，`ha_docs_writer` / `ha_test_engineer` 只负责文档草案，`ha_reviewer*` / `ha_prototype_reviewer` 只负责风险报告，`ha_writer_* / ha_lane_* / ha_prototype_writer` 是唯一写入执行者。
7. 写入类交接只能使用 `write_packet`；非 writer/lane 角色禁止接收写入包。
8. 交接失败时，必须显式写明 `fail_back_to`；禁止隐式兜底、静默降级或“默认成功”。

## 1. 正式三种包协议（packet layer）

> 正式下发包只有三种：`scope_packet`、`review_packet`、`write_packet`。
> 子代理回传不是第四种包，而是“对已接收包的结构化回执”；其格式受 `multi_agent.md` 约束。

### 1.1 共用包头（所有包必须包含）

- `packet_type`：包类型，只允许 `scope_packet | review_packet | write_packet`。
- `packet_id`：本次包实例 ID；同一包重试时保持稳定，便于追踪重放。
- `handoff_id`：交接事件 ID，必须对应本文件第 2 节的某个 `HOF-*`。
- `producer_role`：发包角色；正式发包通常只能是 `default`。
- `consumer_role`：收包角色；必须与角色职责匹配。
- `objective`：本次交接要达成的单一目标，禁止把多个无关目标混在同一包里。
- `constraints`：必须遵守的边界，如“禁止写入”“仅限指定目录”“不得扩范围”。
- `evidence_path`：证据入口列表，用于把下游任务锚定到真相源。
- `gate_rule`：本包被视为“完成/可消费”前必须满足的门禁条件。
- `fail_back_to`：失败回流落点，推荐写成 `default:analyze|design|develop|evaluate`。
- `required_output`：要求回传的稳定字段；默认至少包括 `结论 / 证据 / 缺失或未确认`。

推荐最小结构：

```yaml
packet_type: scope_packet
packet_id: PKT-SCOPE-001
handoff_id: HOF-02
producer_role: default
consumer_role: ha_explorer_fast
objective: 锁定 reviewer 需要审查的真实代码范围
constraints: [只读, 禁止扩范围, 禁止写文件]
evidence_path:
  - ./memory-protocol.md#1-context-pack-v1
  - ../../helloagents-v8-codex-adapter/examples/agents/ha-docs-writer.toml
gate_rule: 至少回传 3 个有效证据锚点，并列出未确认项
fail_back_to: default:analyze
required_output: [结论, 证据, 缺失/未确认]
```

### 1.2 `scope_packet`

适用角色：`ha_explorer_fast`、`ha_explorer_deep`、`ha_product`、`ha_ui_designer`、`ha_docs_writer`

用途：把“范围收敛、证据定位、可粘贴结论生成”统一成只读任务包，避免探索阶段越界成评审或写入。

专属字段：

- `scope_hint`：主代理给出的范围提示，如模块名、目录、流程节点、页面入口。
- `keywords`：检索关键词或命中词，用于快速收敛证据面。
- `files_or_dirs`：允许读取的文件或目录列表；超出即视为越界。
- `must_find`：必须找到的证据，如“入口文件”“接口定义”“权限校验点”。
- `stop_conditions`：停止条件，如“找到 3 个锚点即停止”“只深挖 1 条链路”。
- `deliverables`：期望产出，如“影响面清单”“可粘贴文案”“待确认项”。
- `source_reports`：可选；用于引用前序 explorer / docs 类回执，而不是重复扫描全部上下文。

接收后必须遵守：

1. 只在 `files_or_dirs` 或 `scope_hint` 指定范围内工作。
2. 只能做范围收敛、证据提取、结构化说明，不得给出最终风险裁决。
3. 不得发起写入、测试、构建、提交等副作用操作。
4. 回传中必须显式标出“已确认 / 未确认”。
5. `ha_reviewer` 不属于 `scope_packet` 默认适用角色；若需要审查，先让 explorer 产出 scope 回执，再通过 `review_packet` 的 `source_reports` 引用。

### 1.3 `review_packet`

适用角色：`ha_reviewer`、`ha_test_engineer`、`ha_prototype_reviewer`

用途：把“风险识别、阻断建议、测试/回归关注点、契约缺口、原型专项放行风险”统一成只读审查包；其中 `ha_test_engineer` 更侧重测试文档、回归矩阵与放行建议，`ha_prototype_reviewer` 更侧重原型保真度、框架同步、导出完整性与进入正式开发前的阻断项。

专属字段：

- `scope_files`：待审查文件列表；允许是文件、目录或补丁范围。
- `review_focus`：本轮审查关注点，如正确性、安全性、回归风险、类型安全、测试可测性。
- `must_check`：必须检查的关键项，如权限点、边界条件、空值路径、兼容性。
- `severity_scale`：风险等级口径，默认 `low | medium | high`。
- `required_verdict`：必须回传的裁决，默认 `block | warn | pass`。
- `source_reports`：可选；通常来自 explorer 的范围收敛回执或 writer 的补丁回执。

接收后必须遵守：

1. reviewer 只能输出风险报告、阻断项、测试建议、契约缺口与建议下一步，不得直接改代码或改文档口径。
2. reviewer 不得声明“已通过测试”除非主代理提供真实回执。
3. 审查结论必须附上证据锚点，并与 `required_verdict`、`severity_scale` 对齐。

### 1.4 `write_packet`

适用角色：`ha_writer_backend`、`ha_writer_frontend`、`ha_lane_backend`、`ha_lane_frontend`、`ha_prototype_writer`

用途：把“唯一写入执行者”的工作边界显式冻结，确保并发写入不打架、不会抢主代理资源；其中 owner=`prototype_frontend` 只能签发给 `ha_prototype_writer`。

专属字段：

- `ownership`：写入所有权说明；必须明确到角色、lane、目录或文件集合。
- `target_files`：允许修改的目标文件清单。
- `forbidden_files`：明确禁止修改的文件清单，尤其是共享契约、SSOT、主代理独占资源。
- `expected_change`：预期改动摘要，只描述本包允许完成的最小变更。
- `acceptance_criteria`：主代理收口标准，如“补丁可回读”“字段命名不变”“不扩 API 口径”。
- `main_owned_resources`：主代理独占资源，如测试执行、合入、`helloagents/wiki/*`、`CHANGELOG`、共享配置文件。
- `rollback_hint`：失败或冲突时的回退指引，如“停止写入并回传冲突文件”。
- `owner` 与 `consumer_role` 的合法映射固定为：`backend -> ha_writer_backend|ha_lane_backend`、`frontend -> ha_writer_frontend|ha_lane_frontend`、`prototype_frontend -> ha_prototype_writer`、`default -> default`。

接收后必须遵守：

1. writer/lane 只能修改 `target_files`，不得碰 `forbidden_files` 和 `main_owned_resources`。
2. writer/lane 不得自行扩范围、改协议口径、跑测试、改主代理的验收结论。
3. 回传必须包含 `写入包ID`、`修改结果`、`自检证据`；失败时必须写明原因与冲突点。
4. 若发现目标文件与其他包存在所有权冲突，必须立即停止并按 `fail_back_to` 回流。

## 2. 交接事件清单（最小覆盖集）

### HOF-01：memory-layer -> `default`

- 输入：`Context Pack v1`
- 作用：让主代理接收已确认事实、冻结口径、未决项与最小任务意图。
- 输出：阶段判定、是否需要发包、以及接下来应下发的包类型。
- 失败回流：`default:evaluate` 或 `default:analyze`

### HOF-02：`default` -> explorer/product/ui/docs

- 输入：`scope_packet`
- 适用角色：`ha_explorer_fast`、`ha_explorer_deep`、`ha_product`、`ha_ui_designer`、`ha_docs_writer`
- 作用：做范围收敛、证据定位、可粘贴结论整理。
- 输出：遵循 `scope_packet.required_output` 的结构化回执（默认最小字段：`结论 / 证据 / 缺失/未确认`）。
- 失败回流：`default:analyze`

### HOF-03：`default` -> reviewer/test/prototype-review

- 输入：`review_packet`
- 适用角色：`ha_reviewer`、`ha_test_engineer`、`ha_prototype_reviewer`
- 作用：做风险识别、裁决建议、测试矩阵建议、契约缺口与阻断清单；`ha_test_engineer` 负责把测试文档草案与放行建议结构化回传，`ha_prototype_reviewer` 负责把原型专项阻断项与放行建议结构化回传。
- 输出：遵循 reviewer / test / prototype-review 的例外模板回执。
- 失败回流：`default:design`，必要时可回到 `default:analyze`

### HOF-04：`default` -> writer/lane backend

- 输入：`write_packet`
- 适用角色：`ha_writer_backend`、`ha_lane_backend`
- 作用：在后端文件所有权边界内受控写入。
- 输出：写入回执 + 自检证据锚点。
- 失败回流：`default:develop`

### HOF-05：`default` -> writer/lane frontend

- 输入：`write_packet`
- 适用角色：`ha_writer_frontend`、`ha_lane_frontend`
- 作用：在正式前端文件所有权边界内受控写入；不承接 `prototype_frontend` 原型源码工程目录。
- 输出：写入回执 + 自检证据锚点。
- 失败回流：`default:develop`

### HOF-06：`default` -> prototype writer

- 输入：`write_packet`
- 适用角色：`ha_prototype_writer`
- 作用：在 design 阶段、owner=`prototype_frontend` 的原型源码工程目录内受控写入（如 `deliverables/prototype/**`），用于在正式开发前固化原型交付物。
- 输出：写入回执 + 自检证据锚点。
- 失败回流：`default:design`

### HOF-07：sub-agent -> `default`（统一回传）

- 输入：子代理对已接收包的执行结果。
- 说明：这不是新的正式包类型，而是“针对某个 `packet_id` 的结构化回执”。
- 最小回传要求：必须带上 `packet_id`、`handoff_id`、结论、证据、缺失/未确认；writer 额外带写入结果与自检。
- 消费方式：只能由 `default` 消费并决定是否继续发下一个正式包。

### HOF-08：`default` -> phase gate / release

- 输入：已有 `scope_packet` / `review_packet` / `write_packet` 的全部回执。
- 作用：主代理做阶段门禁裁决，如 `pass | fail | back_to_design | back_to_analyze`。
- 输出：最终阶段结论与下一步动作；这是一条裁决记录，不新增第四种正式包。
- 失败回流：按 `state.md` 的阶段门禁回流。

## 3. 与 Context Pack v1 的关系

1. `Context Pack v1` 是上位容器，负责承载事实、冻结口径、未决项与最小任务意图。
2. `handoff_payload` 只是“可被正式交接实例化”的中间层，不应长期停留在泛化状态。
3. 一旦 `default` 明确了目标角色和任务目的，就必须把 `handoff_payload` 实例化为三种正式包之一：`scope_packet`、`review_packet`、`write_packet`。
4. 若当前上下文不足以实例化正式包，主代理必须先补证据或回到 `open_questions`，而不是让子代理自行猜测。
5. `multi_agent.md#4` 约束的是“回执格式”，本文件约束的是“发包格式与交接事件”。两者必须同时满足。

## 4. 最小示例

### 4.1 `scope_packet`

```yaml
packet_type: scope_packet
packet_id: PKT-SCOPE-REVIEW-001
handoff_id: HOF-02
producer_role: default
consumer_role: ha_explorer_fast
objective: 锁定 reviewer 所需的真实改动范围
constraints: [只读, 禁止扩范围, 禁止风险裁决]
evidence_path: [docs/需求真相源_HelloAgents_v8_图片协作蓝图.md]
gate_rule: 至少返回 3 个证据锚点
fail_back_to: default:analyze
required_output: [结论, 证据, 缺失/未确认]
scope_hint: reviewer 绑定与审查链路
keywords: [ha_reviewer, reviewer, handoff]
files_or_dirs: [../examples, .]
must_find: [角色绑定点, 审查入口]
stop_conditions: [找到 3 个锚点即停止]
deliverables: [范围收敛结论, 证据锚点]
```

### 4.2 `review_packet`

```yaml
packet_type: review_packet
packet_id: PKT-REVIEW-001
handoff_id: HOF-03
producer_role: default
consumer_role: ha_reviewer
objective: 对写入前方案做风险裁决
constraints: [只读, 禁止改文件]
evidence_path: [./handoff.md, ./multi_agent.md]
gate_rule: 必须输出 verdict 与风险等级
fail_back_to: default:design
required_output: [结论, 证据, 缺失/未确认, 裁决建议, 风险]
scope_files: [./handoff.md]
review_focus: [协议一致性, 角色越界风险, 回流路径完整性]
must_check: [handoff_id, gate_rule, fail_back_to]
severity_scale: low|medium|high
required_verdict: block|warn|pass

# 若 consumer_role = ha_test_engineer，可复用同一包头，但 objective / required_output 建议改为：
# objective: 对测试方案、回归范围与 release gate 草案做测试守门
# required_output: [结论, 证据, 缺失/未确认, 测试建议, 放行建议, 风险]
```

### 4.3 `write_packet`

```yaml
packet_type: write_packet
packet_id: PKT-WRITE-001
handoff_id: HOF-04
producer_role: default
consumer_role: ha_writer_backend
objective: 在指定文件内落地最小协议改动
constraints: [仅改 target_files, 禁止改共享契约, 禁止跑测试]
evidence_path: [./handoff.md, ./memory-protocol.md]
gate_rule: 必须回传写入结果与自检锚点
fail_back_to: default:develop
required_output: [结论, 证据, 缺失/未确认, 写入包ID, 修改结果, 自检]
ownership: reviewer-bindings
target_files: [../../helloagents-v8-codex-adapter/examples/agents/ha-reviewer.toml]
forbidden_files: [../SKILL.md, ./memory-protocol.md]
expected_change: 补齐默认 reviewer 的技能绑定说明
acceptance_criteria: [不改角色职责, 不改共享协议]
main_owned_resources: [测试执行, 合入, SSOT 文档]
rollback_hint: 发现冲突立即停止并回传冲突文件
```
