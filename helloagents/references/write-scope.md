# `write_scope` 语法规范（v1，强制）

> 目标：让 “多会话并行” 在工程上可被自动校验、可阻断冲突，而不是靠自觉。

## 1. 语法（v1）

- 字段名：`write_scope`
- 类型：字符串
- 分隔符：`|`（竖线）
- 每一项：repo 根目录相对路径（统一用 `/`）

示例：

- 目录前缀：`src/backend/|src/shared/`
- 单文件：`pom.xml|src/app.ts`
- 混合：`src/frontend/|src/api/client.ts`

## 2. 规则（强制）

### 2.1 目录项 vs 文件项

- **目录项**：必须以 `/` 结尾，表示“目录前缀”（包含其下所有文件）
- **文件项**：不得以 `/` 结尾，表示“单文件”

### 2.2 禁止项（hard fail）

- 绝对路径：如 `D:/...`、`C:\\...`、`/etc/...`
- 上跳：包含 `..`
- 反斜杠：包含 `\`
- glob/正则元字符：包含 `* ? [ ] { } ( )`（占位符 `[?]` 例外，见下）
- 空项：出现 `||` 或首尾 `|`

### 2.2.1 占位符（允许，但仅用于未开工阶段）

- 占位符：`[?]` / `TBD`（用于“尚未确定写入边界”的临时标记，不表示真实路径）
- 开工门禁：运行 `validate_package.py --require-executable`（或 `--require-finalized`）前，必须替换为合法的相对路径集合
- 越界检查：`check_write_scope_diff.py` 会阻断占位符并提示先补齐 `write_scope`

### 2.3 互斥性（跨可执行台账 hard fail）

任意两本“可执行台账”的 `write_scope` 不得出现：

- 完全相同项（例如都包含 `src/`）
- 前缀包含关系（例如 A 为 `src/`，B 为 `src/app/` 或 `src/app.ts`）

> 注：前缀包含关系会导致文件/目录归属不唯一，是最常见的“多会话互撞”根因。

### 2.4 主控保留文件（默认不允许被 lane 台账占用）

以下文件默认只允许主控会话串行回写，不得出现在 lane 台账 `write_scope`：

- `manifest.md`
- `outputs/task.md`
- `tracks/acceptance/release-gate.md`
- `ledgers/index.md`

> 说明：上面列的是“包内相对路径”。由于 `write_scope` 的每一项是 **repo 根相对路径**，所以当方案包位于 `<package-prefix>/` 时，实际写入项应为：  
> - `<package-prefix>/manifest.md`  
> - `<package-prefix>/outputs/task.md`  
> - `<package-prefix>/tracks/acceptance/release-gate.md`  
> - `<package-prefix>/ledgers/index.md`

如确需写入上述文件，必须满足两个条件：

1. 台账声明 `lane=meta`（或等价字段），且明确“只允许主控会话执行”
2. `validate_package.py` 能识别并仅允许 1 本 meta 台账占用这些路径（>1 直接 hard fail）

## 3. 为什么 v1 禁止 glob

v1 选择“可判重”的受限语法来保证自动化门禁可落地；当后续需要 glob 能力时，必须同时提供：

- glob 展开后的 `owned_paths_snapshot`（可被校验）
- 更严格的冲突检测与可解释报错

