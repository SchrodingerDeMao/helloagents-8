# Track: 高保真原型交付物

> **@prototype_intent:** UNKNOWN（待澄清/禁止继续生成实施包）
> **@prototype_delivery:** UNKNOWN（待澄清/禁止继续生成实施包）
> **@prototype_framework_sync:** UNKNOWN（待澄清/禁止继续生成实施包）
> **@prototype_framework_name:** [待补充]
> **@prototype_workspace_dir:** [原型源码工程目录]
> **@prototype_output_dir:** [原型交付物导出目录]
> **@prototype_reviewer_role:** ha_prototype_reviewer
> **@prototype_writer_role:** ha_prototype_writer

## 产出前置判定
- [待补充] 创建方案包时是否设置高保真原型与判断依据
- [待补充] 若尚未确认是否设置原型，必须先阻断并发起需求澄清

## 需求澄清闭环
- [待补充] 交付物类型：HTML / VUE / REACT
- [待补充] 是否与当前项目框架同步；若同步，说明框架/脚手架/组件库真相源
- [待补充] 若选择 `VUE / REACT + SYNC_WITH_PROJECT`，则按“面向复用的框架适配原型”执行，目标是便于后续正式前端复制、迁移与复用
- [待补充] 若选择 `HTML`，则按“高保真演示原型”执行，重点是展示与验证，复用性弱于前两者
- [待补充] 静态原型边界：允许假数据、不接真实接口、不混写正式业务代码
- [待补充] 当前仍阻塞原型产出的信息（若无写“无”）

## 原型工程环境
- [待补充] 原型源码工程目录（若复用现有前端工程，填写具体工程根目录，不能使用通配符）
- [待补充] 原型交付物导出目录（可填写具体目录；若只是约定页面落点，可填写范围路径如 `src/views/modules/security-*`）
- [待补充] 入口文件 / 页面路由约定（Vue 工程可注明 `src/main.ts` 或 `src/main.js`）
- [待补充] 目录归属：单独原型项目环境，或“复用现有前端工程”
- [待补充] 责任角色：`ha_prototype_reviewer` 负责原型专项审查，`ha_prototype_writer` 负责原型实现

## 交付与验收
- [待补充] 页面清单与可访问路径
- [待补充] 截图/录屏/静态导出物位置
- [待补充] 原型专项评审结论
- [待补充] 若方案包设置了原型，“完成原型放行后，方可进入正式开发”的切换条件与放行结论
