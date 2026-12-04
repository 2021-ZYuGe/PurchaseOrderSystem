# backend/

重构后的服务端，前后端分离中的“后端”。只提供 JSON 接口，不返回 HTML。

当前状态：空目录，等待重构第二阶段。

规划内容：
- `api/`     按资源拆分的路由（products / suppliers / contracts / orders / documents / sync / system）
- `core/`    领域逻辑，从 `工具/` 迁入，迁移期间不修改逻辑
- `migrations/` 数据库版本迁移，每条一个事务
- `main.py`  应用入口

旧服务端 `工具/打开系统_静默.py` 在重构期间保持可用，不删除、不修改。
详细方案见 `docs/重构方案.md`。
