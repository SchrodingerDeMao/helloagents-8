---
name: helloagents-v9-java-springboot-sop
description: Java/Spring Boot 后端改造 SOP：分层定位→契约对齐→最小改动实现→验证回归。适用于修改 `.java`、Controller/Service/Mapper、MyBatis-Plus、DTO/VO/DO、MapStruct、权限/校验等。
---

> 注：这是 HelloAgents v9 内置 vendored 版本，技能名为 `helloagents-v9-java-springboot-sop`，用于避免与全局同名 `java-springboot-sop` 冲突。

<EXTREMELY-IMPORTANT>
只要用户需求涉及 Java 代码修改（.java）、Spring Boot、Controller/Service/Mapper、MyBatis-Plus、DTO/VO/DO、接口校验与权限，就必须使用本技能。
</EXTREMELY-IMPORTANT>

默认已执行 `gpt-cn-skill-router` 的技能路由与全局约束，本技能只补充 Java/Spring Boot 场景 SOP。

# 1. 入口判断（命中条件）

命中任意一条即可：
- 用户明确说要改 Java / Spring Boot / 后端
- 用户给出或暗示文件扩展名为 `.java`
- 提到 Controller/Service/Mapper/DO/VO/DTO、MyBatis-Plus、MapStruct、Maven

# 2. 最小执行 SOP

1) 明确“要改什么”（接口/逻辑/表/字段/校验/权限）与成功标准；若不清晰先提问补齐。
2) 锁定改动边界：按分层路径定位 Controller → Service → DAL（Mapper/Repository）→ DO/SQL。
3) 契约对齐：
   - 有文档/接口说明时先对齐文档（字段/状态/路径/权限），再改代码。
   - 未在真相源中找到的字段/状态/接口：明确说明并提问确认，禁止猜。
4) 实现原则：最小必要修改；不改无关命名/结构；避免跨模块直连数据库（跨域走 API 包/接口）。
5) 校验与权限：检查参数校验（如 @Valid/@Validated）、权限注解（如 @PreAuthorize）与数据权限/租户注入影响。
6) 回归验证：先跑最小范围测试/启动验证，再扩大到模块级构建；必要时补充最小单测或接口回归步骤。

# 3. 输出门禁（必含）

- 命中技能：本技能
- 真相源：本次对齐的文档/代码路径
- 影响面：涉及的接口/类/表/回归点
- 验证步骤：可执行命令或最小验证路径
- 工具调用简报：若使用 MCP，按全局规范输出

# 4. 知识库参考（通用优先顺序）

- 项目内规范/约束：`AGENTS.md`、`README.md`、`docs/**`（若存在）
- 模块与启动入口：`pom.xml`、各子模块 `pom.xml`、启动类（按项目实际）
- 架构/分层约束：项目内架构文档（若存在），以及现有代码分层约定
- 业务真相源：项目内方案文档/接口文档/字段字典（若存在）
- 若项目提供“项目专用后端技能”（例如 `<project>-java-springboot-sop`），优先叠加执行

# 5. 最小验证命令（示例）

- Maven 构建：`mvn -DskipTests package` 或 `mvn -pl <module> -am -DskipTests package`
- 运行：`mvn -pl <module> spring-boot:run -Dspring-boot.run.profiles=<profile>`
- 测试：`mvn test`（有测试时）

# 6. 常用定位关键词（给 code-index）

- 分层：`controller`、`service`、`dal`、`Mapper`、`DO`、`ReqVO`、`RespVO`、`Convert`
- 校验/权限：`@Validated`、`@Valid`、`@PreAuthorize`、`DataPermission`、`tenant`
