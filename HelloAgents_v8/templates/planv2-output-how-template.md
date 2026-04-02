# 视图-技术设计: [功能名称]

## 说明
- 本文件由 `harden_package.py` 生成并覆盖。
- 主代理收口 tracks 后统一生成 outputs。

## 口径与证据
- `tracks/frontend/implementation-and-interaction.md`
- `tracks/backend/api-spec.md`
- `tracks/ui/prototype-spec.md`
- `tracks/ui/prototype-delivery.md`
- `tracks/test/test-cases.md`
- `tracks/test/test-procedure.md`
- `tracks/implementation/write-packets.md`
- `tracks/implementation/execution-packets/backend.md`
- `tracks/implementation/execution-packets/frontend.md`
- `tracks/implementation/execution-packets/prototype-frontend.md`
- `tracks/implementation/execution-packets/default.md`
- `tracks/implementation/owner-matrix.md`

## 链接索引
- `tracks/*` 为真相源，`outputs/*` 为只读执行视图。
- 若当前方案包存在 `tracks/implementation/document-link-matrix.md`，`outputs/how.md` 必须显式回链该增强轨道，用于说明新增真相源、依赖传播与同步边界。
- 如需调整事实性口径，请先更新 `tracks/*`，再重新执行 `harden_package.py`。
