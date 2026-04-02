# 多代理并行规范（HelloAgents_v8 / 方案 C）

## 1. 总体原则

- 主代理负责：调度、裁决、正式发包、补丁合入、测试、验收、知识库同步，以及方案包 / 知识库 / 共享 SSOT 的串行写入。
- 共享状态源写入只允许主代理执行：`outputs/task.md`、master issues CSV、`tracks/acceptance/release-gate.md` 的真实回写必须由主代理通过显式脚本完成；子代理只能读取快照、lane worklist 或提交补丁证据。
- 子代理负责：只读收敛、风险审查、文档补齐或受控写入；多代理场景下，正式代码子代理写入只允许 `ha_writer_* / ha_lane_* / ha_prototype_writer` 执行。
- 原型轨道与正式前端轨道分离：owner=`prototype_frontend` 只允许 `ha_prototype_writer` 写入。
- 阶段 A/B 未冻结完成前，不并行写码。
- 没有 owner matrix，不并行写同一批文件。

## 2. 角色矩阵

| 角色 | 默认输入 | 默认输出 | 是否允许写入 |
| --- | --- | --- | --- |
| `default` | 用户需求 + 全量上下文 | 方案定稿、`execution-packets/*.md` 明细、最终验收 | 是 |
| `monitor` | 等待中的任务 | 进度摘要 | 否 |
| `ha_explorer_fast` | `scope_packet` | 入口、引用分布、证据锚点 | 否 |
| `ha_explorer_deep` | `scope_packet` | 关键链路、权限/状态链路证据 | 否 |
| `ha_product` | `scope_packet` | PRD/业务流程/验收口径补充段落 | 否 |
| `ha_ui_designer` | `scope_packet` | 交互流程、原型规范、高保真原型交付轨道、页面状态、前端实现要点 | 否 |
| `ha_docs_writer` | `scope_packet` | 前端实现文档、后端接口文档、前后端对接文档草案 | 否 |
| `ha_test_engineer` | `review_packet` | 测试用例、测试步骤、回归范围、门禁草案 | 否 |
| `ha_prototype_reviewer` | `review_packet` | 原型保真度、框架同步、交付完整性、原型放行风险 | 否 |
| `ha_reviewer` | `review_packet` | 风险、release gate、裁决建议、契约缺口 | 否 |
| `ha_writer_backend / ha_lane_backend` | `write_packet`（载体为 `execution-packets/backend.md`） | 后端受控补丁与证据 | 是 |
| `ha_writer_frontend / ha_lane_frontend` | `write_packet`（载体为 `execution-packets/frontend.md`） | 正式前端受控补丁与证据 | 是 |
| `ha_prototype_writer` | `write_packet`（载体为 `execution-packets/prototype-frontend.md`） | 原型工程与导出物补丁及证据 | 是 |

说明：`default` 允许串行维护方案包、知识库、共享 SSOT 与 owner=`default` 的执行包；“唯一写入执行者”特指子代理正式代码写入角色。

## 3. 标准流转

1. 主代理创建或读取方案包。
2. 主代理签发 `scope_packet` 给只读子代理。
3. 子代理回传“可直接粘贴内容 + 证据锚点”。
4. 主代理把建议定稿到 `tracks/*`，完成阶段 A（需求澄清、文档先行与方案冻结）。
5. 主代理运行 `harden` / `validate`，确认 `outputs/task.md` 已生成阶段化执行视图。
6. 若需要高保真原型，则在 design 阶段继续完成阶段 B：由 `ha_prototype_writer` 独立落原型源码工程目录，并由 `ha_prototype_reviewer` 完成放行复核。
7. 主代理依据 `owner-matrix.md` 与 `execution-packets/*.md` 签发写入任务，进入阶段 C（正式并行开发）。
8. 在阶段 C 完成后，由主代理进入阶段 D：串行合入、测试、验收与 release gate 更新。
9. 无原型阶段别名与状态主源模式统一以 `state.md` 的“统一执行口径（SSOT）”章节为准；本规范只保留多代理协作所需的最小摘要，不再重复完整别名/枚举定义。

<a id="3.3"></a>

### 3.3 explorer 分片模板（默认 scope）

- 默认 slice：`BACKEND / FRONTEND / DB / DOCS_CONFIG`，按需求裁剪为 2~4 片，上限 4。
- 每个 slice 的 `scope_packet` 至少包含：`scope_hint`、`keywords`、`files_or_dirs`、`must_find`、`stop_conditions`。
- 第 1 轮只做“锚点存在性 / 关键词命中 / 引用分布”核验；第 2 轮仅在主代理明确要求时，再补 1~2 个 `ha_explorer_deep` 深挖关键链路。
- `ha_reviewer` 默认不消费 `scope_packet`；如需审查，先让 explorer 回传 scope 结果，再通过 `review_packet` 的 `source_reports` 引用。

## 4. execution-packets 文件最低要求

每个 `tracks/implementation/execution-packets/*.md` 至少包含（用于承载 `write_packet` 的执行明细）：

- `packet_id`
- `owner`
- `consumer_role`
- 目标模块 / 文件列表
- 不可修改边界
- 依赖前提
- 实现验收标准
- 需要回传的证据

## 5. owner matrix 最低要求

- 每个角色的负责模块。
- 可写文件路径。
- 若存在高保真原型，明确 `prototype_frontend -> deliverables/prototype/**` 的工程目录、输出目录与授权写入角色 `ha_prototype_writer`。
- 串行资源（同一接口、同一迁移脚本、同一配置文件）。
- 联调顺序与依赖关系。

## 6. 常用并行组合

- 阶段 A（需求澄清、文档先行与方案冻结）：`ha_product + ha_ui_designer + ha_docs_writer + ha_test_engineer + ha_prototype_reviewer + ha_reviewer`
- 范围收敛阶段：`ha_explorer_fast + ha_explorer_deep`
- 阶段 B（原型专项澄清/冻结/放行，按需）：`ha_ui_designer + ha_prototype_reviewer` 先冻结原型 tracks，再由 `ha_prototype_writer` 在 design 阶段落原型工程并完成评审。
- 阶段 C（正式并行开发）：仅在阶段 A/B 已冻结放行后，才进入 `ha_lane_backend + ha_lane_frontend` 或 `ha_writer_backend + ha_writer_frontend`

## 7. 禁止项

- 子代理之间直接传递未签发内容。
- writer/lane 修改未授权文件。
- `ha_writer_frontend` / `ha_lane_frontend` 写入 `prototype_frontend`。
- reviewer 代替主代理裁决是否上线。
- monitor 参与写入或测试。

## 8. 验收门禁

主代理最终至少检查：

- 阶段 A/B/C/D 的执行结果与方案包、代码是否一致。
- 高保真原型（如需）是否按 `tracks/ui/prototype-delivery.md` 交付并与正式前端实现口径一致。
- 测试是否覆盖 release gate 中的阻断项。
- 接口变更是否同步知识库。
- `outputs/task.md` 是否完成收口，并保持正确的阶段化执行视图。
