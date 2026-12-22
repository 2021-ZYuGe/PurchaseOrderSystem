# backend/

重构后的服务端，前后端分离中的“后端”。只提供 JSON 接口，不返回 HTML。

当前状态（2026-12-15）：
- 目录已重排：本目录在项目根的 `backend/`；前端源码在 `frontend/`，运维脚本在 `scripts/`。
- `core/` 里有三份副本（`store.py`、`contract_parser.py`、`docgen.py`），与 `scripts/` 下的原件并存；`contract_parser.py` 与 `scripts/_工具_生成数据库.py` 必须逐字节相同。
- 依赖：内置 `runtime/`（Python 3.13）已装 FastAPI / uvicorn / click / python-docx，版本钉在 `requirements.txt`（2026-12-21 补上原来漏掉的 `python-docx==1.2.0`）。**不要用 `D:\Python315` 装**——3.15 的轮子在 3.13 上用不了。
- 合同来源目录可在数据更新页 `/data` 编辑；接口为 `GET/PUT /api/settings/contract-sources` 与 `POST /api/settings/contract-sources/pick-directory`。保存写回当前加载的配置文件（`CAIGOU_CONFIG` 优先，否则 `config/本机.json`），只替换 `contract_sources` 保留其它字段，UTF-8、2 空格缩进、临时文件后原子替换；保存前重读磁盘，文件缺失/JSON 损坏/结构异常拒绝且不覆盖；不生成 `.bak`、不写 `data/`。保存成功后立即更新内存配置与扫描缓存（无需重启，`/api/health`、`/api/system/info`、`/api/contract_status` 立即生效），更新进行中返回 409。目录校验拒绝磁盘/共享根目录、程序目录及其上级与内部子目录；错误 detail 只返回行下标与原因、不含绝对路径。
- 目录选择框：`POST /api/settings/contract-sources/pick-directory`，Windows 用 ctypes 直接调原生选择文件夹（无 tkinter/PowerShell 依赖），macOS 用系统 `osascript` 的 `choose folder`（2026-12-21，未真机验证）；取消返回 `path: null`；弹窗失败返回可读错误（503），输入框仍可手输；同时只允许打开一个。
- 同步：`POST /api/sync_contracts` 先强制清空待导入扫描缓存并重扫；待导入 `.docx` 为 0 时也启动完整更新（跳过合并，仍执行旧版 `.doc` 补录与数据导出），完成消息说明「没有需要导入的新合同」及 `.doc` 补录份数；未配置目录或更新中返回错误。
- 数据总览编辑（2026-12-22）：`PUT /api/suppliers`（`store.save_supplier_edit`）改名 / 同名合并 + 档案字段，全链路改 8 张表 + 3 个历史 JSON 并重建 `data.js`，写前自动备份；`PUT /api/products/{code}`（`store.save_product_edit`）改名称/规格/别名/分类/供应商归属/已有图片切换，名称或规格变化同步 `contract_item_prices`、`historical_order_items` 与 `合同提取记录.json`，撞名确认后合并；两者均事务提交并递增 `catalog_revision`。不做曾用名自动映射、不做上传新图、不做供应商删除/停用；合同台账只读。前端保存前统一弹一次确认框。

启动（在项目根目录）：
- 双击 `start.bat`：单进程、自动开浏览器；端口取配置，被占用时拒绝启动（不抢旧系统）
- macOS 代码兼容入口 `start.command`（同一套 `backend.serve`；优先用包内 `runtime/bin/python3` 或 `.venv/bin/python3`，否则 `python3`；首次复制后可能需要 `chmod +x start.command`；未真机验证）
- 等价命令：`runtime\python.exe -m backend.serve`
- 开发时也可以：`runtime\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8899`

后端托管前端在 `/`（`frontend/dist/`，构建产物）；运行时接口：`/__ping`、`/__alive`、`/__bye`、`/__stop`。页面全关约 6 秒后服务自动退出（一键更新中不退出）。`/图片`、`/_生成合同`、`/data.js`、`/favicon.ico` 始终来自 `static/`。

配置：照项目根的 `config/本机.example.json` 建 `config/本机.json`（不进 git）；也可用环境变量 `CAIGOU_CONFIG`、`CAIGOU_PORT`、`CAIGOU_MACHINE_NAME`。2026-12-21 起：配置文件**不存在**时首次启动自动生成默认骨架（空 `contract_sources`、端口 8899、主机名）并照常启动，由前端首次配置向导引导选择本机合同目录；JSON 坏了、缺 `contract_sources` 键、端口非法仍启动失败并逐条列出问题；`contract_sources: []` 是合法的“未配置”，页面会显示引导而不是“0 份待导入”。缺 `data/purchase.db` 时启动自动用 `store.ensure_empty_database()` 建空库（只建表结构，不迁移旧 JSON/旧缓存，不自动清空已有库）。`CAIGOU_STATIC_DIR` 可覆盖前端静态目录（默认 `frontend/dist`）。

错误响应统一 `{code, message, detail}`；每个响应带 `X-Request-ID`，日志用同一个 ID 串联。

接口（2026-12-15，全部同步 `def`、Pydantic 契约；`/docs` 可看，`/openapi.json` 是契约）：
- 系统：`GET /api/health`、`GET /api/system/freshness`、`GET /api/system/info`
- 设置：`GET /api/settings/contract-sources`、`PUT /api/settings/contract-sources`、`POST /api/settings/contract-sources/pick-directory`
- 产品：`GET /api/products?q=&supplier=&category=&limit=&offset=`、`GET /api/products/facets`、`GET /api/products/match?name=&spec=`、`PUT /api/products/{code}`
- 供应商：`GET /api/suppliers?q=&limit=&offset=`（含档案 `profile`）、`PUT /api/suppliers`、`GET /api/suppliers/{name}/status?today=`
- 合同：`GET /api/contracts?q=&supplier=&supplier_exact=&limit=&offset=`（含 `party_a` / `start_date` / `end_date`）、`GET /api/contracts/expiry?today=`、`POST` / `DELETE /api/contracts/terms`
- 文档：`POST /api/documents/contract`、`POST /api/documents/info-sheet`
- 同步：`GET /api/sync/pending`（只读）；导入动作已迁到旧接口兼容层（`POST /api/sync_contracts`）
- 订单：暂无端点（下单不落库，订单历史另立变更）

旧接口（兼容层；路径与响应形状照旧页面，失败也返回 HTTP 200 + `{ok:false,error}`）：
`/api/archive`、`/api/make_contract`、`/api/make_info_sheet`、`/api/contract_status`、`/api/contract_expiry`、`/api/save_contract_term`、`/api/delete_contract_term`、`/api/sync_contracts`、`/api/sync_status`、`/api/save_supplier`

规划内容：
- `api/`     按资源拆分的路由（products / suppliers / contracts / orders / documents / sync / system）
- `core/`    领域逻辑，从 `scripts/` 迁入，迁移期间不修改逻辑
- `migrations/` 数据库版本迁移：`migrate(db_path)` 整批一个事务，每条 SAVEPOINT，失败整批回滚；有 pending 时先做 `.backup`。当前版本：1 基线、2 收录索引改 `contract_no` 主键（5.1/5.2/5.5）
- `backup.py` 升级前备份：SQLite backup API → 临时文件 → `integrity_check` → 原子改名；`restore_database` 恢复前先安全备份
- `updater.py` 五步更新/回滚（下载校验 → 备份 → 白名单逐项换入 → 迁移 → 落定）。**按白名单替换** `backend/`、`frontend/`、`scripts/`、`templates/`、`start.bat`；`static/`、`runtime/`、`data/`、`config/`、`archive/` 永不替换，包内含这些目录直接拒绝。从项目根之外运行：`runtime\python.exe -m backend.updater --source <包>`，或 `--manifest latest.json --current <版本> --channel beta`
- `version_manifest.py` 灰度：`latest.json` 的 paused / channel / min_version 决策；paused 时不安装
- `crash.py` 未捕获异常写 `data/日志/crash_*.txt`（500 中间件 + 进程/线程钩子；版本与目录都在报告里）
- `path_guard.py` 更新期间数据目录写白名单：只允许 `backup`（`data/backups/`）与 `restore`（`data/purchase.db`）
- `main.py`  应用入口

旧服务端已归档到 `archive/旧服务/`，不参与运行。
详细方案见 `docs/重构方案.md`。
