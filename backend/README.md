# backend/

重构后的服务端，前后端分离中的“后端”。只提供 JSON 接口，不返回 HTML。

当前状态（2026-12-04）：
- 阶段 1 已完成：`core/` 里有三份副本（`store.py`、`contract_parser.py`、`docgen.py`），与 `工具/` 下的原件并存，入口仍走旧服务。
- 依赖已就绪：内置 `运行环境`（Python 3.13）已装 FastAPI / uvicorn / click，版本钉在 `requirements.txt`。**不要用 `D:\Python315` 装**——3.15 的轮子在 3.13 上用不了。
- 阶段 2 开始：`api/`、`services/`、`repositories/`、`main.py`。

规划内容：
- `api/`     按资源拆分的路由（products / suppliers / contracts / orders / documents / sync / system）
- `core/`    领域逻辑，从 `工具/` 迁入，迁移期间不修改逻辑
- `migrations/` 数据库版本迁移，每条一个事务
- `main.py`  应用入口

旧服务端 `工具/打开系统_静默.py` 在重构期间保持可用，不删除、不修改。
详细方案见 `docs/重构方案.md`。
