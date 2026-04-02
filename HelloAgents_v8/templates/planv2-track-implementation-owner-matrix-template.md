# Track: 文件所有权矩阵

| owner | 范围 | 允许修改 | 禁止修改 | 串行资源 | 依赖/联调顺序 | 建议执行角色 |
| --- | --- | --- | --- | --- | --- | --- |
| backend | 后端目录/文件 | [待补充] | [待补充] | [待补充] | [待补充] | `ha_writer_backend` / `ha_lane_backend` |
| frontend | 前端目录/文件 | [待补充] | [待补充] | [待补充] | [待补充] | `ha_writer_frontend` / `ha_lane_frontend` |
| prototype_frontend | 高保真原型工程（如 `deliverables/prototype/**`） | [待补充] | [待补充] | [待补充] | [待补充] | `ha_prototype_writer` |
| default | 共享契约/验收/输出 | [待补充] | [待补充] | [待补充] | [待补充] | `default` |
