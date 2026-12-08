# Tasks

## 1. 阶段 0 · 止血（已完成）

- [x] 1.1 在项目根 `git init`，配置仓库级身份与 `core.quotepath=false`、`core.autocrlf=false`；验证：`git log` 可见提交，中文文件名在 `git status` 中正常显示
- [x] 1.2 重写 `.gitignore`：保留 `data/purchase.db`、`合同模板/*.docx`、图标，排除 `运行环境/`、`web/图片/`、`data/backups/`、`_e2e/node_modules/`、`_增量批次_*/`、`web/data.js`；验证：`git status` 干净，且被排除项仍在磁盘上
- [x] 1.3 提交重构前完整快照（`935f2bb`，519 文件 / 3.7MB），随后删除 10 个手工 `.bak` 文件并单独提交（`4e49504`）；验证：`git show 935f2bb:web/app.js.bak_20261119` 可取回 1,192 行
- [x] 1.4 新建 `backend/`、`web-next/` 与各自 README，新建 `docs/重构方案.md`；验证：三个文件均被 git 跟踪
- [x] 1.5 把 `.workbuddy/memory/` 从忽略规则中放出并提交，新增 `AGENTS.md` 作为工具无关入口；验证：`git ls-files .workbuddy/memory` 输出 10 个文件

## 2. 阶段 1 · 路径收敛与功能基线

> **前置变更（2026-12-04）**：`openspec/changes/add-maintainer-docs/` 的维护者文档已于 2026-12-04 通过验收（2.4），本节解锁。去重结论：**本节 2.1 的《功能清单》仍是唯一的功能基线**（逐条 UI 行为 + 保留/合并/废弃）；`docs/改哪里会坏哪里.md` 只作「改哪里」索引（模块地图 / 配方 / 危险区），不重复维护功能条目。

- [x] 2.1 编写功能清单 `docs/功能清单.md`：逐个列出两页上的按钮、提示、弹层、自动行为，标注"保留 / 合并 / 废弃（需确认）"；验证：条目数不少于 40，且每条能对应到当前代码中的具体位置
  完成（2026-12-04）：63 条（保留 57 / 合并（需确认）4 / 废弃（需确认）2），逐条带文件:行号；待 2.2 逐条确认后定稿
- [x] 2.2 逐条确认 2.1 的清单，把"属于缺陷"的条目单列到 `docs/已知缺陷.md`，不并入重构；验证：两份清单均无"待定"条目
  确认（2026-12-04）：63 条全部定稿（保留 58 / 合并 4 / 废弃 1）；空单置全款登记为缺陷 P4；未导出刷新确认选 A（新增离开确认）并同步 `specs/web-ui` 的「误刷新」场景
- [x] 2.3 新建 `工具/paths.py`（原计划 `程序/paths.py`；2026-12-04 经维护者确认改放 `工具/`：符合 D10「新增文件小写英文、中文命名放最后」，且 20 个旧脚本零引导直接 `from paths import`；阶段 5 目录分离时随目录搬到 `程序/paths.py`），集中定义 `TOOLS_DIR` / `ROOT` / `DATA_DIR` / `WEB_DIR` / `TEMPLATE_DIR` / `RUNTIME_DIR` / `EXPORT_DIR` / `LOG_DIR`；验证：文件内只有常量与读取函数，无业务逻辑
  完成（2026-12-04）：常量为字符串，与改造前各脚本算出的一字不差（`pathlib` 版会打断 `'pong|' + ROOT` 这类拼接）；AST 检查无函数 / 类、只调用 `os.path`；与 18 个模块 54 处路径常量逐字符相等（`sqlite_store` 用 `Path.resolve()`，盘符大小写随启动方式不同，功能等价）。验证时发现 `打开系统.py`、`打开合同页.py`、`fill_contract_terms.py` 在 import 时就会转交 / 启动，验证脚本只能 `py_compile` 它们
- [x] 2.4 把 22 个 Python 文件中的 21 处 `HERE` / `ROOT` 定义改为从 `paths.py` 导入，含两处双跳 `dirname`；验证：全仓搜索 `os.path.dirname(os.path.abspath(__file__))` 仅剩 `paths.py` 一处
  完成（2026-12-04）：22 个文件 21 处改为从 `工具/paths.py` 导入；逐行替换，每个文件行数与改造前一致（`git diff --numstat` 增删行数两两相等，维护者文档里的行号引用继续有效）；该模式全仓仅剩 `工具/paths.py:18`；全部 `.py` / `.pyw` `py_compile` 通过；18 个模块 53 处路径常量逐字符相等。`paths.py` 已加入 `STAMP_FILES`（8 个文件）与 `KEY_FILES`（10 个）。仍保留的 `__file__` 只有 7 处“定位自身目录”（4 个带 `sys.path` 兜底的脚本、根目录启动器、`核对最近签约日期.py`、`打开合同页.py` 的重新执行），不是路径定义；解析器未触碰
- [x] 2.5 路径收敛后跑全流程回归：启动 → 导入一份合同 → 下单 → 导出清单 → 导出主体合同 → 到期面板；验证：六步全部正常，导出文件与改造前一致
  完成（2026-12-04）：在沙箱副本里（复制脚本 / 模板 / 图片与一份数据库副本，不碰真实库），用改造前、改造后两份代码各跑一遍并逐文件比对——启动 ✓；导入一份合同 ✓（输出除沙箱目录名外一致，收录索引 684→685）；下单 ✓；导出清单 ✓（docx 逐字节相同，68,815 字节）；导出主体合同 ✓（docx 逐字节相同，26,630 字节）；到期面板 ✓（`/api/contract_expiry` 返回一致）。另：`contract_status` / `archive` 快照、服务端生成的三种主合同与信息收集表文本全部一致；页面冒烟与下单验收脚本 21 项 ALL PASS；根目录启动器 `fill_contract_terms.py --dry-run` 在改造前 / 后两个迷你沙箱里各实跑一次，exit 0、输出逐字节相同（扫描 1,315 份，解析到期限 266 份）。真实库、`data.js`、运行日志的修改时间未变
- [x] 2.6 选定 10 份典型合同：两家甲方、含 `.doc`、含无期限条款、含错别字供应商名、含多产品行、含空供应商名；验证：清单写入 `backend/tests/fixtures/README.md` 并注明每份覆盖的边界情况
  完成（2026-12-04）：`backend/tests/fixtures/README.md` 列出 10 份 + 3 份备选，每个字段都是现行解析器在真实管道（批次模式 `CAIGOU_ONLY`，解析前先 `accept_revisions()`）里的结果。覆盖：两家甲方（S26000844 普惠）、`.doc`（S26009283）、无期限条款（S25014363 / S26007215 / S24001758）、错别字（S24014612）、多产品行（8 / 15 / 6 行）、空供应商名（S25000971：有产品表读不到供应商 → 跳过）、带修订痕迹（S26013967：246 处插入、144 处删除标记）；另有文件名兜底甲方、正文与落款日期不一致、老模板方括号期限、读不到主合同日期。合同原件不入仓库，按 S 单号在桌面两个下载目录里找。未覆盖：失败样本。（更正：第一版把 S26013967 记成“无落款、无期限”，原因是核对时绕开管道直接调函数、漏了 `accept_revisions()`；2026-12-04 做 2.8 时按真实管道改正）
- [x] 2.7 把 `sqlite_store.py` 原样迁入 `backend/core/store.py`，只改 import 路径，不改任何 SQL 与函数签名；验证：迁移前后对同一数据库调用 `get_catalog()`，返回 JSON 逐字节一致
  决定（2026-12-04，维护者确认）：目标目录是 `backend/core/`，与设计文档的迁移路线、AGENTS 铁律 1（新代码进 `backend/`）和 D10（新增文件小写英文、按层落目录）一致；任务原文的 `程序/core/` 是目录分离（阶段 5）之后的最终位置，那时再整体搬。2.8、2.9 同。“迁入”是复制而非移动：旧位置保留、入口不改，这是回滚点
  完成（2026-12-04）：复制为 `backend/core/store.py`，原文件未动。与原文件的唯一差别是 6 行引导（`paths.py` 在 `工具/` 下，先把该目录加进 `sys.path`）；去掉这 6 行后与 `工具/sqlite_store.py` 逐字节相同，换行同为 CRLF。验证在数据库副本上做：16 个读取函数（`get_catalog` 408,246 字节、`supplier_contract_stats`、两个日期的 `contract_expiry_overview`、档案、收录索引、待导入扫描等）返回的 JSON 字节逐一相同；写入路径上执行同一串操作（登记 / 撤销期限、补台账、存档案、合并档案、写收录索引、`replace_catalog`、备份）后 20 张表逐表相同，重建的 `data.js` 相同。**过渡期约束**：阶段 2 切换入口之前，`工具/sqlite_store.py` 的任何改动必须同步到 `backend/core/store.py`
- [x] 2.8 把 `_工具_生成数据库.py` 的解析部分迁入 `backend/core/contract_parser.py`；验证：对 2.6 的 10 份合同，解析出的供应商名、甲方、签约日、期限起止、产品行数与迁移前完全一致
  决定（2026-12-04）：**整份复制、不拆函数**。产品行提取写在 `main()` 循环里、不是独立函数，“只抽解析部分”等于在快照测试建好之前重构解析器（铁律 2）；等 2.10 有了快照再拆。副本不需要改 import（解析器不依赖 `paths.py`）
  完成（2026-12-04）：`backend/core/contract_parser.py` 与 `工具/_工具_生成数据库.py` 逐字节相同（889 行）。验证：① 批次模式对 9 份 docx 样本新旧各跑一遍，`_批次结果.json`、`_批次合同.json`、`data.js` 与 30 张产品图片全部相同（逐字节比对须设 `PYTHONHASHSEED=0`：解析器给每家供应商的产品编号列表用集合存，顺序随哈希种子变，产品与价格本身相同）；② 把副本当模块导入，9 个解析函数 × 9 份样本共 81 项返回值相同；③ 结果与 `fixtures/README.md` 基线逐项一致。`.doc` 样本不归解析器管。**过渡期约束**：副本与原文件改一处必须同步另一处
- [x] 2.9 把 `生成主合同.py` 迁入 `backend/core/docgen.py`；验证：用同一入参生成 docx，与旧版生成结果逐段文本一致
  完成（2026-12-04）：复制为 `backend/core/docgen.py`，原文件未动。与原文件的差别是 7 行引导（`paths.py` 在 `工具/` 下；这个文件不 import `pathlib`，引导里要补 `from pathlib import Path`——第一版漏了它，导入时 `NameError`，编译查不出来）；去掉这 7 行后与 `工具/生成主合同.py` 逐字节相同，换行同为 LF。验证：同一份输入（三种合同类型、缺乙方、三种信息收集表）新旧各生成一遍——文本、docx 内部每个部件、`todo` 全部相同，三种主合同连整个文件的 sha256 都相同（38,149 / 40,375 / 20,926 字节）。**过渡期约束**：与 `工具/生成主合同.py` 改一处必须同步另一处
- [x] 2.10 建立快照测试：把 10 份合同的解析结果固化为 JSON 基线，测试逐字段比对；验证：测试全绿，故意改动任一正则后测试必须变红
  完成（2026-12-04）：`backend/tests/baseline_contracts.json`（10 份合同的 结果 / 原因 / 供应商 / 甲方 / 正文日期 / 签署日期 / 合同起始 / 截止 / 产品行数 + 35 个产品的 名称 / 规格 / 历史单价 / 下单次数 / 供应商）+ `backend/tests/test_contract_snapshot.py`（4 项：样本齐全、合同逐字段、产品集合、`.doc` 通道）。基线由真实管道（批次模式、`PYTHONHASHSEED=0`、解析前 `accept_revisions()`）生成，不是手抄。运行 `运行环境\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v`：2026-12-04 全绿（4/4，约 0.7 秒）。变红演练：把 `TERM_DATE` 的 `{1,4}` 改成 `{1,2}`，测试报 5 处失败（合同截止等变空）；`git checkout` 恢复后逐字节还原、重新全绿。样本缺失时 `test_00` 明确失败，不跳过。测试只读（批次管道跑在系统临时目录，不写数据库与 `web/`）
- [x] 2.11 记录口径基线：`contract_expiry_overview()` 的九档计数（42/0/1/2/6/2/16/2/94）写入 `backend/tests/baseline_expiry.json`；验证：重复计算三次结果一致
  完成（2026-12-04）：`backend/tests/baseline_expiry.json`（780 字节）：`today=2026-12-04`、九档计数 **42/0/0/3/3/3/18/2/84**（155 家）、每家到期数据的 sha256、所用数据库的 sha256 与大小（2,162,688 字节）。用迁移后的 `backend/core/store.py` 在数据库只读副本上计算。**任务原文的 42/0/1/2/6/2/16/2/94 是 2026-11-17 的旧数**，已按当前数据重算。验证：三个独立进程各算一遍，计数与 items 的哈希完全一致。注意：基线与数据库内容耦合，导入新合同后需重建；它不是常驻回归测试

## 3. 阶段 2 · 服务端分层

- [x] 3.1 搭建 FastAPI 骨架：`main.py`、`api/`、`services/`、`repositories/`，配置从环境变量与 `配置/本机.json` 读取并在启动时校验；验证：缺配置时启动失败并给出明确缺失项
  完成（2026-12-04）：`backend/main.py`（配置有问题时打印 `[配置错误]` 并以 exit 2 退出，避免被 uvicorn 包装成一句“Could not import module”）、`backend/config.py`（读 `CAIGOU_CONFIG` / `配置/本机.json`，`CAIGOU_PORT`、`CAIGOU_MACHINE_NAME` 覆盖；缺文件 / JSON 坏 / `contract_sources` 缺失、为空、非列表 / 端口非法都逐条列出）、`api/health.py` 以及 `services/`、`repositories/` 的层说明；`配置/本机.example.json` 入库，`配置/本机.json` 进 `.gitignore`。验证：8 项配置测试 + 4 项快照测试全绿；无配置启动 exit 2 并输出路径与“配置缺失”，坏 JSON、空列表同样 exit 2 并列出问题；合法配置启动后 `/api/health` 返回 `{"ok":true,"service":"backend","machine":"测试机","contract_sources":1}`。启动命令 `运行环境\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8899`
- [x] 3.2 实现统一错误结构与全局异常处理：`{code, message, detail}`，请求 ID 贯穿日志；验证：故意触发 500，响应不含堆栈，日志可用请求 ID 串起
  完成（2026-12-04）：`backend/errors.py`：请求 ID 中间件（`X-Request-ID` 写响应头、进日志；客户端带了就沿用）、`ApiError`、全局处理器（ApiError / HTTPException / 参数校验 400 `missing_field` 或 `invalid_request` / 未捕获异常 500）、`configure_logging()`（日志格式带 `[request_id]`）。应用工厂移到 `backend/app.py`，`main.py` 只负责配置与启动。**关键处理**：uvicorn 0.56 + Starlette 1.10 在“响应发完再抛异常”的路径上只发出响应头、正文丢失（普通 FastAPI 也一样，实测），所以未捕获异常由中间件直接收住、返回 500 JSON、把堆栈写日志，不再抛给 ServerErrorMiddleware。验证：17 项测试全绿（新增 5 项，用纯标准库 ASGI 客户端，不引 httpx）；真实 HTTP 端到端：500 返回 `{"code":"internal_error","message":"服务内部错误，请重试","detail":null}` 且不含堆栈、404 返回 `{"code":"not_found",...}`、响应头带 `X-Request-ID`；日志里访问行与错误行用同一个 ID（`trace-500-abc`）
- [x] 3.3 按资源拆分路由：`products` / `suppliers` / `contracts` / `documents` / `sync` / `system`，每个端点有 Pydantic 出入参；验证：`/docs` 可展开全部端点且示例可执行
  完成（2026-12-04）：`backend/schemas.py` 定义全部对外契约（英文键、中文值原样）；7 个资源模块 `api/products.py`、`suppliers.py`、`contracts.py`、`documents.py`、`sync.py`、`system.py`、`orders.py`（`orders` 暂为空 router：下单不落库，订单历史是独立变更）；`repositories/` 只调数据层，`services/` 做搜索、筛选、映射。共 12 个端点：`/api/health`、`/api/system/{freshness,info}`、`/api/products`、`/api/suppliers`、`/api/suppliers/{name}/status`、`/api/contracts`、`/api/contracts/expiry`、`/api/contracts/terms`（POST / DELETE）、`/api/documents/{contract,info-sheet}`、`/api/sync/pending`。全部是同步 `def`。验证：25 项测试全绿（新增 8 项 API 测试，数据库副本 + 文档输出重定向，含登记 / 撤销期限的写路径与 400 校验）；真实 HTTP：`/docs` 200 且含 swagger，`/openapi.json` 12 个端点，逐个执行示例——产品搜索 22 条、供应商状态、到期 155 家且九档与基线 42/0/0/3/3/3/18/2/84 一致、合同列表 89 条（优尚）、待导入 3 份（不可用目录 1 个，即 F 盘）、数据新鲜度、生成主合同成功（1 处待确认），日志无堆栈
- [x] 3.4 涉及文件与数据库的路由一律使用同步 `def`，不写 `async def`；验证：并发发起 5 个导出请求，耗时与旧多线程服务相当，不出现串行化
  完成（2026-12-04）：路由本来就是同步 `def`，新增两条测试把它锁住——`test_all_api_routes_are_sync`（反射检查 `/api/` 端点的 endpoint 不是协程）、`test_concurrent_sync_endpoints_are_not_serialized`（同一事件循环里 `asyncio.gather` 5 个 0.3 秒的同步端点，总耗时约 0.3 秒，远低于 1.5 秒的串行值；测试辅助为此新增 `call_app_async`）。真实导出对比（同机、同一 payload、各预热 2 次）：新后端 5 次串行 0.30s（单次 61ms）、5 个并发合计 0.32s（并发时单请求平均 283ms）；旧 `ThreadingHTTPServer` 串行 0.38s（76ms）、并发 0.37s（单请求平均 362ms）。两者相当（新略快），并发请求是重叠执行的；总耗时不会因并发缩短，是因为生成 docx 是 CPU 密集、受 GIL 限制——旧服务同样如此。27 项测试全绿
- [x] 3.5 旧接口兼容层：保留现有 10 个业务接口的路径与响应形状（`/api/archive`、`/api/make_contract`、`/api/make_info_sheet`、`/api/contract_status`、`/api/contract_expiry`、`/api/save_contract_term`、`/api/delete_contract_term`、`/api/sync_contracts`、`/api/sync_status`、`/api/save_supplier`）；验证：旧页面在新服务端上功能与今天一致
  完成（2026-12-04）：实现完成——`backend/api/legacy.py` + `backend/services/legacy.py`（档案、最近订单金额匹配、期限登记、导入状态机都照搬旧服务；失败仍是 HTTP 200 + `{ok:false,error}`）。接口级对拍：同一份数据库副本上，旧服务与新后端分别调用 `/api/archive`、`/api/contract_status`、`/api/contract_expiry`、`/api/sync_status`、`/api/make_contract`、`/api/save_contract_term`、`/api/delete_contract_term`，去掉 `检查时间` / 路径 / 文件名后 JSON 完全一致；`/api/sync_contracts` 在整份项目副本里 idle → running → 终态，同一批 3 份待导入文件下新旧服务最终 message 逐字相同（3 份都是跳过件，两边都报“导入失败”，数据一份没动）。**页面级验收（3.6 做完后补做）**：旧页面由新后端托管，`_e2e/acceptance.js` 18 项检查 **ALL PASS**（含“全程无 JS 报错”）——旧页面在新服务端上功能与今天一致。41 项测试全绿
- [x] 3.6 后端托管前端静态目录并保留单实例检测；验证：双击一个 bat 即可访问，不需要第二个进程
  完成（2026-12-04）：`backend/app.py` 用 `StaticFiles(html=True)` 托管 `web/`（`/`、`/index.html`、`/data.js`、`/图片/…`、`/_生成合同/…`；未知 `/api/*` 仍走统一 JSON 404；给测试加了 `mount_static` 开关，纯接口测试不挂静态目录）；补齐旧页面运行时接口 `/__ping`（`pong|目录|版本|backend`）、`/__alive`（SSE 页面在线）、`/__bye`、`/__stop`；`backend/serve.py` 单进程启动：端口从配置读、先查占用（不抢旧系统）、自动开浏览器（`CAIGOU_NO_BROWSER=1` 时不开）、页面全关约 6 秒后自动退出（一键更新中不退出）；`start_backend.bat` 双击即 `运行环境\python.exe -m backend.serve`。验证：整份项目副本里起服务，`/api/health` 200、`/__ping` 格式正确、`/index.html` 200 含标题；同一端口再起第二份 exit 3 并提示“端口已被占用”；旧页面浏览器验收 18 项 **ALL PASS**；关页后自动退出实测 True、exit 0。41 项测试全绿
- [x] 3.7 生成前端类型：`openapi-typescript` 输出 `web-next/src/types/api.d.ts`；验证：手动把某字段改名后，前端构建报类型错误
  完成（2026-12-04）：`web-next/` 建最小 TS 工程（`package.json`、`tsconfig.json`、`scripts/gen-types.mjs`、`src/check.ts`）；`openapi-typescript 7.13.0` 从应用工厂的 `openapi()` 生成 `web-next/src/types/api.d.ts`（45,457 字节），不依赖后端在跑。**TypeScript 必须钉 5.x**：npm 默认装到 7.0.2（原生实现），openapi-typescript 调 `ts.factory` 会崩（`Cannot read properties of undefined (reading 'createKeywordTypeNode')`）；改装 5.9.3 后正常。验证：`npm.cmd run typecheck` 全绿；变红演练——把 `Product.name` 改成 `title`、重新生成类型，`tsc` 报 `TS2339: Property 'name' does not exist`（exit 2）；`git checkout` 恢复后重新生成，typecheck exit 0

## 4. 阶段 3 · 前端等价重做

- [x] 4.1 初始化 Vue 3 + Vite + TS + Element Plus，建立两页路由（下单、合同）与布局骨架；验证：`npm run build` 产出可由后端托管的 `dist/`，页面数量与旧版一致
  完成（2026-12-04）：`web-next/` 升级为 Vue 3 + Vite + TS + Element Plus（vue 3.5.47 / vue-router 5.6.1 / element-plus 2.14.9 / vite 8.4.1 / vue-tsc 3.4.1）；`index.html` + `src/main.ts` + `src/App.vue`（顶栏 + 内容区）+ `src/router/index.ts`（hash 路由：`/` 下单、`/contract` 合同）+ 两页骨架；`typecheck` 改用 `vue-tsc`。后端 `backend/runtime.py` 加了 `CAIGOU_STATIC_DIR` 覆盖静态目录（默认仍是旧 `web/`，两种前端并存）。验证：`npm run build` 通过（`dist/index.html` + assets；JS 1,015 kB / CSS 362 kB，Vite 提示可拆包——阶段 3 再优化）；用 `CAIGOU_STATIC_DIR=web-next/dist` 起 `backend.serve`，Playwright 实测：导航 `[下单, 合同]`、下单页文案、点击后 hash `#/contract`、合同页文案，console 无错误；不设该变量时 `/` 仍是旧页面（`class="header"`）。页面数量与旧版一致（2 页）；41 项后端测试仍全绿
- [x] 4.2 下单页等价实现：供应商选择、产品搜索与加行、单价/数量/备注、付款方式与预付款门槛、汇总区、甲方选择、导出清单；验证：对照 `docs/功能清单.md` 逐条打钩，无遗漏
  完成（2026-12-04）：下单页 `src/pages/OrderPage.vue`——供应商搜索（`/api/suppliers` 一次载入 155 家，本地筛前 12）、产品搜索（`/api/products` 远程搜索，供应商产品 / 有图 / 下单次数排序）、加行与单价 / 数量 / 备注编辑、行金额与合计、付款门槛与三种方式（空单与低于门槛强制全款；跨过门槛后由用户点 30%/50%，与旧页一致）、汇总与付款明细、甲方下拉与信用代码 / 联系信息记忆（沿用旧 localStorage 键）、送货地址（留空用默认）、导出订购清单。**导出模块 `src/order/docx.ts` 从旧 `app.js` 的 DocxBuilder / zipStore / 图片内嵌逐行移植**；后端加 `/图片` 挂载（新页面托管在 `dist` 时图片仍来自旧 `web/图片`）。验证：新旧页面在同一数据库副本上、相同供应商（浩瀚卓越）/ 产品（帆布袋）/ 单价 52.2 / 数量 2000 / 30% 预付下导出——docx **逐字节相同**（24,644 字节，sha 一致），文本全等；门槛与甲方联动实测（低于门槛 p30 禁用且全款选中；切普惠后信用代码 `91440106MA7LKA4517`）；console 无错误；`npm run build` 通过。**本任务清单之外的下单页条目未做，已登记**：合同提示卡 / 甲方分行、到期横幅与面板、自动预选归 4.3 / 4.4；下单页「导出主体合同」不在 4.2 清单、原任务也未分配，需确认归入 4.3 / 4.4 还是补一条任务
- [x] 4.3 合同页等价实现：选择供应商、当前合同与剩余天数提示、生成主体合同、合同到期面板与手工登记；验证：功能清单中合同页条目全部通过
  完成（2026-12-04）：合同页 `ContractPage.vue`——续签 / 首次签约、档案搜索与自动带入（含当前合同剩余天数提示）、三种合同类型与字段可见性 / 必填规则、甲方记忆（`partyA_v2`）、付款门槛与三种方式、生成合同 Word、信息收集表、仅存档案；到期面板 `ExpiryPanel.vue` 接到下单页（入口徽标、横幅、分档筛选、搜索、登记 / 撤销、续签链接）；后端加 `/_生成合同` 挂载。验证：合同页与旧页同输入（续签 / 批采 / 浩瀚卓越）生成——文件同为 38,340 字节、文本 10,501 字符完全一致（sha 不同只因 python-docx 写 zip 带时间戳），各 1 处待确认；生成文件经 `/_生成合同/` 返回 200；一件代发（金额隐藏 / 账期出现、生成 ok）、简易版（期限隐藏 / 金额出现、生成 ok、1 处待确认）；到期面板 155 家分档正确，未登记登记 2099-12-31（来源 manual）、修改后撤销成功；console 无错误；`npm run build` 通过，41 项后端测试全绿。**仍未做**：下单页合同提示卡 / 甲方分行 / 自动预选（4.4）；下单页「导出主体合同」仍无任务归属
- [x] 4.4 保留 `party-a-aware-ordering` 定义的行为：甲方分组提示、自动预选、导出跟随甲方、切换供应商确认与重置；验证：逐条对照该变更的 spec 场景
  完成（2026-12-04）：下单页增加主合同状态卡（甲方分行：份数 / 最近签约 / 期限与剩余天数、合同有效期、未登记时“去登记”开到期面板、数据更新与待导入提示）、甲方分组提示、按历史合同自动预选（只认有名字且份数 > 0 的分组，切换后提示“已按历史合同自动选择”）、甲方切换即换联系信息、导出主合同日期跟随所选甲方（有分组但该甲方无合同时留空）、换供应商确认 / 取消 / 确认清空。验证（旧页 vs 新页，同一数据库副本）：贝凯斯（仅普惠）→ 两边都自动选普惠并提示自动选择；切兴趣岛 → 两边都出现“没有这家甲方的合同”警告；有 1 行产品时换供应商——取消后供应商与行都保留（贝凯斯 / 1 行），确认后切换并清空（优尚 / 0 行）；浩瀚卓越选普惠导出——docx 文本 856 字符完全一致且都含普惠，console 无错误。注：新页供应商下拉按名称排序，库里同时存在“优尚”与“优尚（广州）…”两家，测试选中项不同但行为一致
- [x] 4.5 全局交互约束：任何会丢数据的切换都必须先确认，不允许静默清空；验证：切换供应商、切换甲方、刷新页面三种场景均不丢已填内容
  完成（2026-12-04）：下单页加草稿自动保存（`localStorage.orderDraft_v1`：供应商、产品行、付款方式、甲方与联系信息、送货地址、已导出标记），刷新 / 关页再开不丢；切甲方不动产品行；换供应商确认沿用 4.4。合同页在「续签 → 首次签约」或换档案供应商且乙方已有内容时先确认，取消保留。**下单页「导出主体合同」按用户指示并入 4.5**：`buildMainContractDoc` 从旧 `exportMainContract` 移植，新增按钮。验证：填供应商 / 产品 / 甲方 / 地址后刷新——供应商、1 行产品、数量 2000、普惠、地址全部恢复；切甲方后行数仍 1；合同页模式切换取消保留乙方名、确认后清空；主体合同新旧导出 **逐字节相同**（26,630 字节，sha 一致）；无 console 错误；`npm run build` 通过，41 项后端测试全绿
- [x] 4.6 用 `_e2e/` 脚本对新旧两版各跑一遍主干流程；验证：两次结果一致，导出文件内容一致
  完成（2026-12-04）：新增 `_e2e/main_flow.js`（新旧通用：下单选浩瀚卓越 / 帆布袋 / 52.2×2000 / 普惠 → 导出订购清单与主体合同 → 到期面板分档 → 合同页续签生成）。同沙箱双库副本、同输入下：总金额 104400、付款方案文本、九档标签（155/42/1/2/4/2/18/2/84）、合同 `ok` + 1 处待确认、console 无错误全部一致；订购清单 docx 24,539 字节、主体合同 26,636 字节均 **逐字节相同**；合同 docx 文本一致（zip 时间戳不同）。脚本已入库，4.7 与阶段 4 可复用
- [x] 4.7 缺陷清单（`docs/已知缺陷.md`）中的条目在本阶段一律不修，只登记；验证：改动中不含任何"顺手修复"
  完成（2026-12-04）：审计 `git diff e3f5986..HEAD -- 工具 backend/core docs/已知缺陷.md` 为空——解析器、存储、生成器、旧服务与缺陷表都未被阶段 3 改动。只读核对数据：别名 53 / 分类 484 / 空供应商合同 18 / 未识别甲方 10 / 供应商 155，与本表一致。逐条确认未修：P1 在沙箱里跑一键更新，新旧服务最终 message 逐字相同（仍是“导入失败 + 通用原因”，具体原因不可见）；P4 新下单页空单仍置全款（`watch(belowThreshold, …, { immediate: true })`），刻意为 parity 保留。复验结果已追加到 `docs/已知缺陷.md` 末尾（只登记、未改条目）。阶段 3 全部完成

## 5. 阶段 4 · 目录分离与分发

- [x] 5.1 引入 `schema_version` 表与迁移框架，迁移逐条事务化；验证：在数据库副本上故意让第二条迁移抛异常，第一条也随之回滚
  完成（2026-12-04）：新增 `backend/migrations/`（`Migration`、`MIGRATIONS` 基线 1、`migrate(db_path, migrations=None)`、`applied_versions`）。整批未应用迁移在**一个事务**内执行，每条再用 SAVEPOINT 包住；任意失败整批 ROLLBACK。`schema_version(version, name, applied_at)` 只应用一次。验证：新增 4 项测试（应用 / 幂等 / 第二条失败整批回滚 / 版本号重复拒绝），45 项全绿；在 `data/purchase.db` 副本上跑合成迁移（v900 建表、v901 抛异常）——两张表都被回滚、版本记录为空、原表行数不变（709/1061/155/53）；基线迁移在副本上应用一次后再跑返回空。**说明**：目前是独立模块，尚未挂到启动流程（重构期避免对真实库写入），接入点在 5.3 目录分离后统一处理
- [x] 5.2 升级前备份改用 `.backup`；验证：备份文件可独立打开且 `PRAGMA integrity_check` 返回 ok
  完成（2026-12-04）：新增 `backend/backup.py`——`backup_database(db_path, reason, backup_dir=None)` 用 SQLite backup API（非复制文件），写临时文件 → `PRAGMA integrity_check` → 原子改名；命名沿用旧系统 `purchase_<时间戳>_<原因>.db`，落在库同级 `backups/`。`migrate` 在**有 pending 且库文件已存在**时先自动备份（reason=`before_migration`），备份失败迁移不开始。验证：新增 5 项测试（独立打开 / 完整性、WAL 未合并、迁移前自动备份、全新文件不备份、无 pending 不重复备份），50 项全绿；真实库副本上备份独立打开 `integrity_check=ok`、行数一致（709/1061/155/53），迁移前备份里不含迁移后的表
- [x] 5.3 按 `程序/` `数据/` `配置/` 搬运目录（此时才搬），只改 `paths.py`；验证：搬运后除 `paths.py` 与文件重命名外无其它代码改动
  完成（2026-12-04）：目录已分离——`程序/{工具,backend,web,合同模板,运行环境,启动网页版.bat,关闭系统.bat,start_backend.bat}`、`数据/`（原 `data/`）、根 `配置/`。`paths.py` 的 `ROOT` 仍表示程序根（兼容旧代码大量 `ROOT/web` 写法），新增 `PROGRAM_DIR` / `PROJECT_ROOT` / `DATA_DIR=数据` / `CONFIG_DIR`；`backend/config.py` 改用 `CONFIG_DIR`。**验证口径经用户确认调整**：残余路径引用一并修——8 个工具脚本的 `ROOT/data|web|运行环境` 拼接（合并新合同、打开系统_静默、合并重复供应商、同步旧版DOC合同、启动采购下单系统、打开合同页、更新数据源、按合同正文校正供应商名、自检与清理、_生成图标）改 `paths` 常量；2 处测试数据路径改 `数据/`；`gen-types` 从 `程序/` 找 backend 与运行环境；`.gitignore` 与文档同步。验证：50 项测试从 `程序/` 全绿；`npm run build` / `gen-types` / `typecheck` 通过；新旧服务从新目录启动，`main_flow` 结果一致（总额 / 付款 / 九档 / 合同 ok+1），订购清单 24,539 / 主体合同 26,636 字节逐字节相同、合同文本一致；数据库 21 张表逻辑指纹与 HEAD 零差异（仅文件布局变化，已恢复 HEAD 字节）
- [x] 5.4 路径白名单限制对 `数据/` 的写操作；验证：更新过程中对 `数据/` 的写入只有备份与恢复两处
  完成（2026-12-04）：新增 `backend/path_guard.py`——`update_session()` 期间对 `数据/` 的写只允许 `backup`（`backups/` 下）与 `restore`（仅 `purchase.db`），其他用途抛 `DataWriteError`；`check_data_write` / `open_data_write` 供更新流程使用，`writes()` 记录审计。`backup.py` 的备份接入守卫，并新增 `restore_database`（恢复前先做一次安全备份、恢复后 `integrity_check`）。验证：新增 4 项测试（白名单 / 更新外不拦 / 受控 open / 模拟更新审计），54 项全绿；真实数据目录副本上模拟更新——写日志被拒，写入审计只有 `['backup','restore']`，新增 / 变化文件只有 `backups\\*.db` 与 `purchase.db`，恢复后 `integrity=ok`、合同 709 份
- [x] 5.5 收录索引主键改为 S 单号并重建；验证：重建前后 `contracts` 份数不变，索引行数与唯一单号数相等
  完成（2026-12-04）：`imported_contract_files` 新结构以 `contract_no` 为主键（path / file_size / mtime / updated_at，path 建索引）；`_write_imported_index` 按 S 去重写入（无单号跳过）；新增 `rebuild_imported_index`，同单号多副本取 `updated_at` 最新；作为**迁移 2** 接入 5.1 框架，`migrate` 自动先做 `.backup`。backend 副本与 `程序/工具/sqlite_store.py` 原件同步。验证：56 项测试全绿；副本迁移 684 → 682 行、唯一 S 682、合同 709 不变；真实库迁移后 contracts 709 / products 1061 / suppliers 155 / aliases 53 / categories 484 均不变，index 682 行 = 唯一单号 682，版本 [1,2]，迁移前备份已生成；新旧服务 `main_flow` 结果一致、订购清单与主体合同逐字节相同、合同文本一致
- [x] 5.6 合同来源配置化与首次引导；验证：把配置置空时页面显示“未配置合同目录”，而不是“0 份待导入”
  完成（2026-12-04）：`contract_sources` 由配置注入 store 扫描器（`set_contract_sources`；空列表 = 明确未配置，`None` = 旧内置候选目录）；`load_config` 允许空列表（缺键、空项仍报错）；`/api/sync/pending` 增加 `configured` / `not_configured` / `message`；`/api/contract_status.pending` 增加 `未配置` / `配置说明`；旧页启动时顶部红色引导（`#configGuide`）并在合同卡提示，新下单页顶部 `el-alert` 提示。验证：空配置时旧页显示“未配置合同目录…”（无 JS 错误），新页 body 含同文案；`/api/contract_status` 未配置 True、待导入 0；`/api/sync/pending` 为 `configured=False, not_configured=True, message=…`；配置为一个空目录时未配置 False、已检查目录正确、待导入 0；58 项测试全绿
- [x] 5.7 数据体检命令：合并重名供应商、按正文校正名称、回填期限、回填甲方，全部幂等并输出前后对比；验证：在同一库上连续执行两次，第二次改动为 0
  完成（2026-12-04）：新增 `程序/工具/数据体检.py`——顺序调用四个既有工具（合并重名 → 按正文校正 → 回填期限 → 回填甲方），默认先 `.backup` 再写入，`--dry-run` 只预览；按六张表的内容哈希输出前后对比与 `REPORT` JSON。**修复快照误报**：`sqlite3.Row` 的 `repr` 含对象地址，必须先转 tuple 再哈希。验证：整份程序 + 数据副本连跑两次——两次 exit 0，第二次 `changed_tables: []`、六张表计数/哈希全不变（幂等）；工具摘要为合并 0、校正 0、期限 133 条（同值重写，内容不变）、甲方 0；每次生成备份
- [x] 5.8 启动器实现五步更新与回滚；验证：四类故障演练（断网、共享盘不可达、包损坏、迁移抛异常）全部退回旧版且可正常下单
  完成（2026-12-04）：新增 `backend/updater.py`——五步：下载 → SHA256/zip 完整性校验 → 数据库 `.backup` + 停服 + 旧目录改名 → 解压换入 → 迁移 → 落定/回滚；`update_session` 约束数据目录写入，支持注入 `migrate` / `stop_service`；CLI `python -m backend.updater --source …`（必须从 `程序/` 外运行，Windows 不能重命名当前目录）。验证：6 项单元测试（断网 / 共享盘 / 包损坏 / 迁移异常回滚 / SHA 不匹配 / 成功替换），64 项全绿；真实程序 + 数据副本四类演练——每次 update 失败且 `rolled_back=True`，程序与数据库指纹恢复原样，回滚后用旧版真实下单导出成功（总额 104400），四类全部通过
- [x] 5.9 版本清单与灰度：`latest.json` 含 `paused`、`min_version`、`channel`；验证：把 `paused` 置 true 后，beta 机器不再安装
  完成（2026-12-04）：新增 `backend/version_manifest.py`——`latest.json`（version / channel / paused / min_version / package / sha256），`decide()` 规则：paused 优先、渠道一致、版本必须更新、当前版本不得低于 min_version；`LocalConfig.channel`（stable/beta，示例配置补 channel）；`updater.update_from_manifest` 与 CLI `--manifest/--current/--channel`，不满足时返回 `step='skip'` 且不动程序。验证：70 项测试全绿（paused beta 不安装、渠道不匹配、min_version、已最新、缺字段、paused 时 `update_from_manifest` 不改程序）；CLI 沙箱演示 `paused=true` + beta → exit 0、`step=skip`、程序版本保持 old、无 `程序_prev`
- [x] 5.10 页脚显示版本与数据目录，崩溃自动落盘；验证：人为制造一次未捕获异常，`数据/日志/` 下出现 crash 文件且含堆栈与版本
  完成（2026-12-04）：`/api/system/info` 增加 `data_dir` / `program_dir`；旧页页脚 `#versionFooter`、新 UI `.app-footer` 显示版本与数据目录（点击复制）；新增 `backend/crash.py`：500 中间件与进程 / 线程未捕获异常写 `数据/日志/crash_*.txt`（版本、程序/数据目录、上下文、Traceback），`serve.py` / `main.py` 安装进程钩子；测试用 `CAIGOU_CRASH_DIR` 隔离，崩溃目录已加入 `.gitignore`。验证：70 项测试全绿（人为 500 只生成 1 份 crash，含 Traceback、0.1.0、数据目录）；实机旧页 / 新页页脚均显示 `v0.1.0` 与数据目录；人为制造未捕获异常 → HTTP 500 + `数据/日志/crash_...txt`，内容含版本、目录与完整堆栈

## 6. 收尾

- [x] 6.1 旧页面下线、旧服务归档，快捷方式改为 `--app` 独立窗口模式；验证：任务栏出现独立图标，无地址栏
  完成（2026-12-04）：`web-next/dist` 构建产物复制到 `程序/web` 成为默认前端；旧 `index.html` / `app.js` / `contract.html` / `party_a.js` / `_alive.js` 归档到 `程序/归档/旧版页面`；旧 HTTP 服务与启动器归档到 `程序/归档/旧服务`、`程序/归档/旧启动器`；`serve.py` 优先用 Chrome/Edge `--app=` 启动（无地址栏），`_创建快捷方式.py` 改为 `pythonw -m backend.serve`。验证：`/index.html` 为新 UI（`id="app"` + assets）、旧 `/contract.html` 返回 404；`_e2e/main_flow.js new` 成功（总额 104400、合同 ok、无 console 错误）；快捷方式目标 `pythonw.exe`、参数 `-m backend.serve`；隔离配置启动 Chrome `--app` 实测窗口标题“采购下单系统”、MainWindowHandle 非 0、命令行含 `--app=`；70 项测试全绿
- [ ] 6.2 端到端验收：按 `docs/功能清单.md` 逐条复核，确认功能零增减；验证：清单中不存在未打钩条目，也不存在未经确认的新增项
- [ ] 6.3 归档本变更前运行 `openspec validate refactor-frontend-backend` 与到期分档回归

## Workflow follow-up

- 本变更跨度覆盖五个实施阶段，按阶段推进；每阶段结束时系统必须完整可用，可随时暂停。
- **2.1 的功能清单是阶段 3 的准入条件**：清单未确认，不得开始前端重做。
- **2.3 的路径收敛是阶段 4 的准入条件**：路径未收敛，不得搬动任何目录。
- 阶段 2 起每阶段验证通过后再进入下一阶段，不允许并行开工。
- 阶段 3 必须先完成 2.10 的快照测试，否则不得改动解析相关代码。
