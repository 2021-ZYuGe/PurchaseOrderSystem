# Tasks

## 1. 共享配置读取、规范化与校验核心

- [x] 1.1 新增 `scripts/contract_sources.py`：`get_config_path()` 按 `CAIGOU_CONFIG` → `config/本机.json` 解析路径；`load_contract_sources()` 正确区分合法空列表与缺失/损坏/结构非法并抛中文错误；让 `backend/config.py` 复用同一路径/读取规则。验证：新增单测覆盖合法、空列表、缺失、坏 JSON、非对象、`contract_sources` 非列表/含空项/非字符串，并确认现有 `test_config_validation.py` 全绿。
- [x] 1.2 在 `backend/services/contract_sources.py` 实现规范化与逐项校验：去首尾空格/成对引号、展开 `~` 与 `%环境变量%`、转绝对路径、Windows 大小写不敏感去重（`normcase`/`normpath`）；校验空项、重复、危险目录、不存在、非目录、不可读，返回 `{index, reason, message}` 且不含目录绝对路径。验证：单测覆盖每种错误原因、盘符根/UNC 根/程序根及其祖先与子目录、含 `..` 与解析路径，断言错误响应无绝对路径与堆栈。
- [x] 1.3 在 `backend/services/contract_sources.py` 实现配置写回：保存前重读磁盘并校验文件存在/JSON 合法/顶层对象/`contract_sources` 为列表；只替换 `contract_sources`，保留其它字段与未知字段；UTF-8 两空格缩进、同目录临时文件 + `os.replace` 原子替换、失败清理临时文件；不生成 `.bak`、不写 `data/`、持有保存互斥锁。验证：单测断言字段保留与新增字段保留、写回 `CAIGOU_CONFIG` 指定文件、坏文件/缺失文件被拒绝且内容不变、模拟写失败不改内存且无残留临时文件与 `.bak`。

## 2. 后端接口、目录选择与即时生效

- [x] 2.1 扩展 `backend/schemas.py` 并新增 `backend/api/settings.py`：`GET /api/settings/contract-sources`、`PUT /api/settings/contract-sources`、`POST /api/settings/contract-sources/pick-directory`；在 `backend/app.py` 注册路由；PUT 成功后更新 `app.state.config` 并调用 `store.set_contract_sources` 清待导入缓存；更新进行中返回 409；校验错误返回 400 统一错误结构。验证：ASGI 单测覆盖未配置/已配置读取、PUT 成功与空列表/重复/非法项错误、保存后 `/api/health`、`/api/system/info`、`/api/contract_status` 立即反映新目录、`/openapi.json` 暴露三个新端点。
- [x] 2.2 新增 `backend/services/folder_picker.py`：Windows ctypes 调原生选择文件夹对话框（STA 初始化、前台窗口作 owner、`BIF_NEWDIALOGSTYLE`、`BFFM_INITIALIZED` 设初始路径、取消返回 `None`、异常转可读错误、进程内互斥锁），服务层按「当前行已填且存在的路径 → 最后已配置目录 → 桌面」选择初始位置；对话框不可用时接口返回可读错误。验证：单测通过 monkeypatch `folder_picker.browse` 覆盖选中、取消、异常、初始位置回退链、并发请求被拒绝；实现后在本机手工点「浏览…」验证弹窗置顶、可取消、选中结果追加。
- [x] 2.3 更新 `backend/README.md`：记录新增配置接口、写盘/保留字段/立即生效规则、目录选择框依赖（ctypes、无 tkinter）与错误降级。验证：核对文中路由路径、请求/响应字段与代码及 `/openapi.json` 一致。

## 3. 完整更新状态机与旧版脚本统一

- [x] 3.1 改造 `backend/services/legacy.py`：`start_sync()` 先强制定向清空待导入扫描缓存并重扫，允许待导入 `.docx` 为 0 时启动完整更新，更新中返回「正在更新中」、未配置目录返回错误；`_sync_worker()` 在空列表时跳过合并子进程但仍执行 `_doc_sync()` 与 `store.export_data_js()`，消息包含「没有需要导入的新合同」及 `.doc` 补录统计，解析失败仍整批不提交并进入 `error`。验证：新增单测（mock 子进程与 `_doc_sync`）覆盖 0 份待导入成功完成、有导入份数、导入失败 error、重复触发拒绝、未配置触发拒绝；既有 `test_legacy_api.py` 回归通过。
- [x] 3.2 修改 `scripts/同步旧版DOC合同.py`、`scripts/回填合同期限.py`、`scripts/建立供应商档案.py`、`scripts/按合同正文校正供应商名.py`：无显式目录参数时统一调用 `load_contract_sources()`；显式命令行/参数目录优先且不再叠加配置目录；空列表、配置缺失/损坏时明确提示或报错并扫描 0 个目录，不回退桌面默认目录或索引推导旧目录；确认 `_doc_sync()` 在每次更新后使用当前配置目录。同步核对 `backend/core/store.py` 与 `scripts/sqlite_store.py` 的目录行为一致。验证：新增单测用临时配置文件与临时数据库副本覆盖四个脚本无参读配置、显式参数优先、空列表提示、缺失/坏 JSON 报错且不扫描桌面旧目录；`同步旧版DOC合同.py` 在后端更新流程中能扫描到新目录的 `.doc`。
- [x] 3.3 更新 `docs/已知缺陷.md`：将 P0「合同来源目录写死」标记为已修，写明核对日期与验收证据（一处配置、四处脚本引用、任意目录可用、空配置提示不回退）。验证：对照原 P0 验收标准逐条核对并检查文档中数字/日期已带核对日期。

## 4. 前端数据更新页编辑、选择框与离开保护

- [x] 4.1 重新生成前端类型（`npm.cmd run gen-types`）并扩展 `frontend/src/api/client.ts`：新增读取/保存合同来源、调用目录选择框的接口函数，传递 `PUT` JSON；解析错误响应并保留 `{code,message,detail}` 中的 `detail.errors` 行下标映射。验证：`npm.cmd run typecheck` 通过，`frontend/src/types/api.d.ts` 包含新模型。
- [x] 4.2 调整 `frontend/src/composables/useSystem.ts` 的 `startSync()`：适配后端 `total=0` 的成功启动与完整更新结果消息，轮询直到 `done/error`，`done` 保持自动刷新，失败保留错误信息供重试；同步状态可供数据更新页禁用编辑/按钮。验证：`npm.cmd run typecheck` 通过，并在临时服务上手动/e2e 验证 0 份待导入时触发更新显示「没有需要导入的新合同」且完成后页面刷新。
- [x] 4.3 改造 `frontend/src/pages/DataPage.vue`「合同来源目录」卡片：可编辑目录列表（修改/移除/添加/保留顺序、至少 1 行限制与提示、重复检测提示、不可用目录标记、行级错误显示）；「保存」「取消」「浏览…」与新增「立即更新」按钮；保存成功用后端规范化结果刷新草稿并立即自动调用 `startSync()`（不弹确认）；待导入卡片原「立即更新」统一为未配置/更新中禁用、点击触发强制重扫更新；无改动/同步中/选择文件夹中禁用保存与编辑；导入失败保持目录已保存并显示原因可重试。验证：`npm.cmd run typecheck` 通过；在隔离临时配置服务上 e2e/手工验证保存→自动更新、0 份待导入提示、失败重试与按钮禁用状态。
- [x] 4.4 实现目录草稿未保存离开保护：`onBeforeRouteLeave` 在 dirty 时弹确认（取消留在本页并保留输入）、`beforeunload` 原生确认、保存成功或取消后清除 dirty 与监听；未配置状态（手改空列表）显示提示并允许添加后保存。验证：隔离实例手工/e2e 验证切换侧栏确认、取消保留编辑、关闭/刷新触发原生确认、保存/取消后不再提示。
- [x] 4.5 更新 `docs/待建能力.md`（将「系统内修改合同来源目录」标为已完成或移除并记录日期）与 `docs/系统全景.md`（合同来源目录可在页内配置、保存即时生效并自动更新、旧脚本统一读配置）。验证：文档描述与实现文案/接口一致，涉及数字带核对日期。

## 5. 集成验证与交付

- [x] 5.1 运行全量后端测试：`runtime\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v`。验证：既有测试与新增测试全部通过，快照与到期基线不因本次改动漂移；若失败必须修复后再勾选。
- [x] 5.2 构建前端并确认产物入库：`npm.cmd run build`（PowerShell 使用 `npm.cmd`）。验证：`vue-tsc --noEmit` 与 Vite 构建成功，`frontend/dist/` 资产哈希更新且页面引用一致。
- [x] 5.3 在隔离临时配置（`CAIGOU_CONFIG` 指向临时副本、临时合同目录、独立端口）上跑数据更新页 e2e/手工流程：编辑多目录、空/重复/非法/危险目录拒绝、保存后自动更新、0 份待导入、导入失败重试、未保存离开确认、保存后 `/api/system/info` 等立即变化。验证：流程全部通过并记录结果；确认本机真实 `config/本机.json` 与 `data/` 未被测试改动。
- [ ] 5.4 在本机真实页面手工验收：点击「浏览…」确认弹窗置顶/取消/选中追加、保存写回真实配置且保留其它字段、立即更新与保存自动更新的文案与进度、1400×900 与 1280 宽布局不溢出；验收后恢复测试前的目录配置。验证：逐项记录验收结果。
- [x] 5.5 追加当日记忆日志到 `.workbuddy/memory/2026-12-15.md`（若实施跨日则写实施当日文件），记录改动文件、验证结果与遗留。验证：日志文件存在且包含关键结论。

## Workflow follow-up

- 实施全部完成后运行 `openspec validate --strict --change configure-contract-sources`，修复所有警告/错误。
- 按项目 OpenSpec 流程归档 `configure-contract-sources` 并同步 `web-ui`、`backend-api`、`runtime-layout` 主规格。
