# 视图-任务清单: [功能名称]

## 1. v2 结构校准

### 1.1 核对真相源结构
- [ ] 核对 `tracks/*` 与 `outputs/*` 基础结构，并确认 `outputs/task.md` 为唯一任务源。
Refs:
- @ssot: tracks/ssot/contract.md#结构约定
- @track: tracks/product/prd.md#目标与范围

### 1.2 执行硬化并验证
- [ ] 执行 `harden_package.py` 生成视图后运行 `validate_package.py`，确保门禁可执行。
Refs:
- @ssot: tracks/ssot/contract.md#门禁
- @track: tracks/test/test-plan.md#验证步骤
