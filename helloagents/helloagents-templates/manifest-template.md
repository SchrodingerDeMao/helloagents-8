# HelloAgents v9 方案包：{{FEATURE}}

> **@delivery_intent:** {{DELIVERY_INTENT}}
> **@prototype_mode:** {{PROTOTYPE_MODE}}
> **@integration_profile:** {{INTEGRATION_PROFILE}}
> **@plan_topology:** {{PLAN_TOPOLOGY}}
> **@package_size_mode:** {{PACKAGE_SIZE_MODE}}
> **@package_kind:** MAIN
> **@parent_package:** NONE
> **@parent_task_node_id:** NONE
> **@parent_ledger_id:** NONE
> **@parent_freeze_at:** NONE
> **@parent_freeze_sha256:** NONE
> **@phase:** {{PHASE}}
> **@requirement_score:** {{REQUIREMENT_SCORE}}
> **@enabled_task_modules:** {{ENABLED_TASK_MODULES}}
> **@frontend_stack:** {{FRONTEND_STACK}}
> **@backend_stack:** {{BACKEND_STACK}}
> **@execution_master:** {{EXECUTION_MASTER}}
> **@schema_truth_source:** {{SCHEMA_TRUTH_SOURCE}}
> **@kb_sync_mode:** {{KB_SYNC_MODE}}
> **@kb_sync_backend_paths:** {{KB_SYNC_BACKEND_PATHS}}
> **@kb_sync_frontend_paths:** {{KB_SYNC_FRONTEND_PATHS}}
> **@kb_sync_integration_paths:** {{KB_SYNC_INTEGRATION_PATHS}}
> **@kb_sync_test_paths:** {{KB_SYNC_TEST_PATHS}}
> **@kb_sync_data_paths:** {{KB_SYNC_DATA_PATHS}}
> **@ssot_version:** {{SSOT_VERSION}}
> **@created_at:** {{CREATED_AT}}

## 说明

- 本方案包采用“SSOT 最少上下文链路”作为硬门禁：`requirement-source -> prd -> schema-baseline -> interaction-model`。
- 下游模块（frontend/backend/ui/integration/test）均为消费者，禁止反向创造字段/状态/流程。
