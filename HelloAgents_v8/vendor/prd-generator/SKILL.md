---
name: helloagents-v8-prd-generator
description: 生成和完善产品需求文档（PRD）。Use when 需要把产品想法整理成结构化 PRD、补齐竞品分析/流程图/模块反馈，或迭代优化现有 PRD。
---

# PRD Generator

> 注：这是 HelloAgents_v8 内置 vendored 版本，技能名已改为 `helloagents-v8-prd-generator`，用于避免与全局同名 `prd-generator` 冲突。

这个技能作为你的产品文档写作伙伴，帮助你从产品想法到完整 PRD 的全过程，包括信息收集、竞品研究、内容生成和迭代优化。

> 在 HelloAgents_v8 的 `ha_product` 只读子代理场景下，本技能默认只产出可直接粘贴到 `tracks/product/*` 的内容，不创建目录、不新建文件；下文的 `mkdir/cd/touch` 仅适用于独立使用时的人为整理方式。

## When to Use This Skill

- 启动新产品或新功能的需求文档
- 将模糊的产品想法转化为正式文档
- 进行竞品分析并整合到需求文档
- 梳理和完善功能性 / 非功能性需求
- 准备产品评审会议材料
- 迭代优化现有 PRD 文档

## When Not to Use

- 只需要一段简短需求说明，而不需要完整 PRD 结构
- 任务重点是技术方案设计、代码实现或测试用例编写
- 已有固定公司 PRD 模板且本技能只需局部润色

## Inputs

- 用户提供的产品想法、功能目标、业务背景
- 用户已有的 PRD 草稿、模块内容或会议纪要
- 需要补充的模块类型：竞品、流程图、模块反馈、完整文档等

## Outputs

- PRD 大纲或完整 PRD 文档
- 竞品分析摘要
- Mermaid 功能流程图
- 模块 review / feedback
- 待确认问题清单与下一步建议

## How to Use

> 说明：下面的命令以 POSIX shell 为例；在 Windows / PowerShell 下可用等价命令，或直接让代理按步骤创建目录与文件。

### 初始化 PRD 项目（独立使用时可选）

在当前文件夹下为 PRD 创建专用文件夹：

```bash
mkdir prd
cd prd
```

创建草稿文件：

```bash
touch prd-draft.md
```

### 常见请求方式

1. 开始 PRD
```text
帮我创建一份PRD，产品是[简要描述产品想法]
```

2. 研究竞品
```text
帮我研究[领域]的竞品，分析他们的优劣势
```

3. 完善模块
```text
帮我完善用户痛点这个模块，目标用户是[描述]
```

4. 获取反馈
```text
我写完了功能概述，帮我 review 一下
```

5. 生成完整文档
```text
基于收集的信息，生成完整的 PRD 文档
```

## Workflow

### 1. 理解产品项目

先询问澄清问题：
- 产品是什么？解决什么问题？
- 目标用户是谁？
- 产品目标是什么？
- 有没有参考竞品？
- 这是新产品还是迭代功能？
- 预期文档详细程度？

### 2. 协作式信息收集

- 帮助用户逐步完善 PRD 各模块
- 标记信息缺口与待研究项
- 不确定时先列 `[待确认]`，不要脑补

> 需要大纲模板、模块模板、竞品模板、流程图模板或 review 清单时，再打开：
> `references/prd-templates.md`

### 3. 竞品研究

当用户请求竞品分析时：
- 搜索相关竞品信息
- 分析核心功能和差异点
- 提取优劣势
- 总结对产品的启示

> 需要竞品分析长示例时，再打开：
> `references/prd-examples-and-playbook.md#2-示例竞品研究`

### 4. 流程图与模块反馈

- 使用 Mermaid 语法生成清晰流程图
- 对用户已写模块提供结构化 feedback
- 给出“优点 / 改进建议 / 具体修改建议 / 思考问题”四段式 review

> 需要流程图模板、反馈模板或完整示例时，再打开：
> `references/prd-templates.md`
> `references/prd-examples-and-playbook.md`

### 5. 最终文档生成

当信息收集完成后：
- 生成完整 PRD
- 检查结构一致性、模块完整性、量化指标与异常场景
- 输出 review 清单供最终评审

## Verification

- 检查输出是否与用户当前请求匹配：大纲 / 模块 / 竞品 / 完整文档之一
- 检查是否保留未确认项，而不是把未知信息写成确定事实
- 检查 PRD 是否包含可执行、可验收的需求表达
- 若生成完整文档，检查是否给出 review 清单或下一步评审建议

## Safety & Guardrails

- 不要把缺失的信息脑补成确定结论
- 不要在没有依据时伪造竞品数据、市场数据或用户研究结论
- 若用户需要真实竞品研究，必须明确区分“已确认信息”与“待验证假设”
- 本技能用于产品文档生成，不替代技术设计、实现排期或代码变更技能

## References

- 模板与结构：`references/prd-templates.md`
- 长示例与工作法：`references/prd-examples-and-playbook.md`
