# 状态管理（HelloAgents_v3）

## 状态变量

- `WORKFLOW_MODE`: `INTERACTIVE | AUTO_FULL | AUTO_PLAN`
- `CURRENT_STAGE`: `EVALUATE | TWEAK | ANALYZE | DESIGN | DEVELOP | KB`
- `MODE_EXECUTION`: `true/false`
- `CREATED_PACKAGE`: 当前设计阶段创建的方案包路径
- `CURRENT_PACKAGE`: 当前执行阶段选中的方案包路径
- `KB_SKIPPED`: 是否跳过知识库操作

## 命令触发状态设置

- `~auto`：`WORKFLOW_MODE=AUTO_FULL`，`CURRENT_STAGE=EVALUATE`
- `~plan`：`WORKFLOW_MODE=AUTO_PLAN`，`CURRENT_STAGE=EVALUATE`
- `~exec`：`MODE_EXECUTION=true`，`CURRENT_STAGE=DEVELOP`
- `~init/~upgrade`：`CURRENT_STAGE=KB`
- 其他命令：按需设置，不强制进入完整流程

## 阶段流转

- `EVALUATE` 判定 `TWEAK` → `TWEAK`
- `EVALUATE` 判定 `LIGHT/STANDARD` → `ANALYZE`
- `ANALYZE` 完成 → `DESIGN`
- `DESIGN` 确认后 → `DEVELOP`
- `DEVELOP` 完成 → 结束并清理状态

## 状态重置协议

在以下场景清理临时状态：
- 流程完成
- 用户取消
- 严重错误终止

清理项：
- `CURRENT_STAGE`
- `MODE_EXECUTION`
- `CREATED_PACKAGE`
- `CURRENT_PACKAGE`
