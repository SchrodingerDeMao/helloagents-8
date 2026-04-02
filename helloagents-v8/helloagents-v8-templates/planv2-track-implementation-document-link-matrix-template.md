# Track: 文档回链矩阵 / 文档依赖图 / 变更影响面

## 目的
- 本文档用于登记本轮新增 Track 文档与 DB 实物入口，避免“文档已创建但未接入主链”。
- 本文档同时回答两个问题：一是“当前方案包怎么依赖这些文档”，二是“改动某处后必须同步哪些文件”。
- Track 文档要求至少接入一个主视图和一个执行/门禁文档；DB 实物允许采用“目录级真相源”方式接入，不要求每个 SQL 在所有 Track 中逐条硬链接。

## 触发条件
- 在默认 17 轨之外新增 Track 文档。
- 引入 DB 实物目录、`00-manifest.md`、`runbook.md`、迁移/回滚/verify SQL 作为方案包真相源。
- 新增 `tracks/implementation/start-here.md` 或同类执行入口文档。
- 同一方案包中出现两层及以上新增真相源，且需要显式定义同步边界。

## 使用方式
- 判断新增文档是否已经进入主链：看“回链矩阵”。
- 判断方案包的依赖传播方向：看“文档依赖图”。
- 判断改一处会波及哪些文件：看“变更影响面表”。

## 需求 / 功能点追溯矩阵（强制）
| traceId | 功能点 | prd | contract | api | test | releaseGate | evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] | [待补充] |

## 文档依赖图
```mermaid
graph TD
  [按当前方案包实际补充]
```

## 依赖分层说明
- 说明：本节出现的 `tracks/backend/data-model-and-ddl.md`、`tracks/implementation/start-here.md` 仅是条件增强场景的示例入口，不属于默认 17 轨硬门禁；未命中触发条件时不要求强行创建。
- 主视图：`outputs/how.md`、`outputs/task.md`
- 契约层：`tracks/backend/api-spec.md`、`tracks/integration/fe-be-contract.md`、`tracks/backend/data-model-and-ddl.md`
- 执行层：`tracks/implementation/start-here.md`、`tracks/implementation/execution-packets/*.md`、`tracks/implementation/owner-matrix.md`
- 门禁层：`tracks/test/test-cases.md`、`tracks/test/test-procedure.md`、`tracks/acceptance/release-gate.md`
- 知识库层：`helloagents/wiki/api.md`、`helloagents/wiki/data.md`、`helloagents/CHANGELOG.md`

## 回链矩阵
| 对象 | 类型 | 主职责 | 主链入口 | 开工属性 | 调整时必须同步 |
| --- | --- | --- | --- | --- | --- |
| `[待补充]` | `[Track 文档/DB 文档/SQL 入口]` | `[待补充]` | `[待补充]` | `[硬门禁/执行入口/知识库同步]` | `[待补充]` |

## 变更影响面表
| 变更项 | 首改真相源 | 必须同步 | 是否阻断开工 | 说明 |
| --- | --- | --- | --- | --- |
| `[待补充]` | `[待补充]` | `[待补充]` | `[是/否]` | `[待补充]` |

## 维护规则
- 新增文档若未进入本文件，不得宣称“已接入方案包主链”。
- 新增 DB 实物若未进入脚本清单、执行口径与本文件，不得宣称“已冻结”。
- 若变更的是接口、权限、状态、稳定 ID 或执行顺序，优先改真相源，再回推执行视图与知识库。
