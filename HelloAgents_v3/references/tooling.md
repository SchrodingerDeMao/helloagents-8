# 工具协同（HelloAgents_v3）

## 目标

- 用“先定位、再精读、再语义确认、最后最小改动”的链路控制风险。

## 决策树

1. 跨文件定位：`code-index`
2. 精读片段：Desktop Commander（优先 offset/length）
3. 语义确认：`mcp-lsp-bridge`
4. 文件改动：`apply_patch`
5. 测试验证：项目测试命令

## code-index 最小流程

1. `set_project_path(<项目根目录>)`
2. `refresh_index`
3. 仅在符号级分析需要时执行 `build_deep_index`

## 实践约束

- 先 `find_files` 再 `search_code_advanced`，避免盲扫。
- 命中后优先读取局部，不直接整文件全文。
- 每次改动后立即执行最小验证。

## 失败降级

- `code-index` 不可用：使用 Desktop Commander 搜索兜底。
- `mcp-lsp-bridge` 不可用：回退为文本定位 + 更强测试验证。

## 常见反模式

- 过度读取无关文件。
- 大批量一次性改动。
- 未验证就进入下一阶段。
