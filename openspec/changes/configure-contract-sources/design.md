# Design

## Context

- 现状（2026-12-15 核对）：合同来源目录由 `config/本机.json` 的 `contract_sources` 提供；启动时 `backend/config.py::load_config()` 校验并构造不可变 `LocalConfig`，`backend/app.py` 把它放进 `app.state.config` 并调用 `store.set_contract_sources(config.contract_sources)`。`backend/core/store.py::scan_pending_contracts()` 读取全局 `_CONTRACT_SOURCES` 扫描待导入；`set_contract_sources` 会清空待导入缓存。`/api/contract_status`（旧接口）返回 `freshness` 与 `pending`（含 `已检查目录`、`不可用目录`、`待导入数量`、`未配置`、`配置说明` 等中文键）。
- 数据更新页 `frontend/src/pages/DataPage.vue` 目前只读展示目录与待导入信息；共享状态在 `frontend/src/composables/useSystem.ts`（`pendingInfo`、`syncing`、`syncMessage`、`startSync()`、`refreshStatus()`）。
- 一键更新走旧接口 `POST /api/sync_contracts` → `backend/services/legacy.py::start_sync()` / `_sync_worker()`：当前待导入 `路径清单` 为空时 `start_sync()` 直接返回「没有检测到需要导入的新合同」；`_sync_worker` 在导入完成后调用 `_doc_sync()`（加载 `scripts/同步旧版DOC合同.py` 并 `sync(quiet=True)`）与 `store.export_data_js()`。前端 `startSync()` 调 `POST /api/sync_contracts` 后每 1.5 秒轮询 `/api/sync_status`，`state === 'done'` 时 `location.reload()`。
- 旧 `.doc` 同步与其它历史脚本：`scripts/同步旧版DOC合同.py::_doc_files()` 和 `scripts/回填合同期限.py` 使用 `scripts/sqlite_store.py::_candidate_contract_dirs()`（从收录索引与写死的桌面 `合同下载`、`易快报合同下载/合同下载` 推导）；`scripts/建立供应商档案.py` 使用写死 `CANDIDATE_DIRS`；`scripts/按合同正文校正供应商名.py` 使用写死 `DIRS`。`scripts/sqlite_store.py` 与 `backend/core/store.py` 目前仅有路径引导头与少量空白/可读性差异，涉及目录行为的改动两边同步。
- 运行环境约束：内置 `runtime/python.exe` 为嵌入式 Python，**没有 tkinter**（`import tkinter` 报 ModuleNotFoundError），已装 `ctypes`；项目不上线、只在本机/内网单机运行（A 形态），浏览器通过 `--app` 打开本机服务。`backend/errors.py` 已提供统一错误结构 `{code,message,detail}` 与 `ApiError`；`backend-api` 主规格禁止错误响应包含堆栈、SQL 或文件系统绝对路径。
- 前端构建需 Node（`D:\\nodejs`，PowerShell 里必须用 `npm.cmd`），`frontend/dist/` 入库；类型由 `frontend/scripts/gen-types.mjs` 从 OpenAPI 生成到 `frontend/src/types/api.d.ts`。

## Goals / Non-Goals

**Goals:**
- 在数据更新页安全地读取、编辑、校验、保存多目录 `contract_sources`，保存即写回 `config/本机.json` 并立即生效。
- 提供 Windows 原生文件夹选择框且保留手动输入降级路径；拦截会导致误扫模板/系统的危险目录。
- 保存后自动重扫并执行完整更新（含 0 份 `.docx` 时的旧版 `.doc` 补录）；提供始终可按需触发的「立即更新」；失败不静默、不回滚已保存的目录配置。
- 统一所有读取合同目录的脚本到同一份配置，空/缺失配置不兜底桌面旧目录，销账 `docs/已知缺陷.md` P0。
- 不改数据库结构、合同数据、解析器与业务口径；不写 `data/`。

**Non-Goals:**
- 不做自动探测候选目录（桌面/下载/OneDrive 等）的首次引导页；由用户通过输入或文件夹选择框指定。
- 不做每个已配置目录的单独待导入份数统计（维持现有整体待导入状态）。
- 不移动、复制或删除用户的合同文件；不自动创建目录。
- 不做多选文件夹、目录拖拽排序；不新增前端依赖或独立设置页。
- 不改 `data/` 写白名单，不为配置文件生成 `.bak`。

## Decisions

### D1 接口与分层

- 新增 `backend/api/settings.py`（`APIRouter(prefix='/api/settings')`），在 `backend/app.py` 注册：
  - `GET /api/settings/contract-sources` → `schemas.ContractSourcesState`：`{configured: bool, sources: list[str]}`（直接读 `app.state.config.contract_sources`，不推断、不补候选）。
  - `PUT /api/settings/contract-sources`，请求 `schemas.ContractSourcesUpdate {sources: list[str]}` → 200 `ContractSourcesState`。只接受 JSON 字符串数组；任务中不信任客户端，所有规范化/校验/去重在后端重新执行。
  - `POST /api/settings/contract-sources/pick-directory`，请求 `schemas.PickDirectoryRequest {initial_path: Optional[str] = None}` → `schemas.PickedDirectory {path: Optional[str]}`（取消为 `null`）。
- 业务逻辑放新服务 `backend/services/contract_sources.py`（规范化、校验、危险路径判断、配置写回、读取/更新状态、目录选择协调）；Windows 系统调用单独放 `backend/services/folder_picker.py`，便于在测试中替换。控制器只做请求解析、调用服务与更新 `app.state.config`；服务层不接收 HTTP 请求对象。
- 校验错误使用 `ApiError(400, 'invalid_contract_sources', '合同来源目录校验未通过', detail={'errors': [...]})`，每个元素 `{index, reason, message}`；`reason` 为稳定枚举（如 `empty_path`、`duplicate_source`、`forbidden_root`、`not_found`、`not_directory`、`unreadable`、`config_invalid` 等），`message` 为中文原因。**不在错误响应里放目录绝对路径**（遵守 `backend-api` 既有约束）；前端用下标对应到自己的输入行展示路径与原因。

### D2 路径规范化、校验顺序与危险目录拦截

- 规范化（新增到 `backend/services/contract_sources.py`，并让脚本读取路径的规范化/校验语义一致）：
  1. `str.strip()` 后去掉成对的首尾单/双引号（用户常从资源管理器"复制文件地址"带入）；
  2. `os.path.expandvars()` + `os.path.expanduser()`；
  3. `os.path.abspath()`（Windows 下生成绝对路径）；
  4. 去重键用 `os.path.normcase(os.path.normpath(path))`（Windows 大小写不敏感、斜杠/尾部分隔符等价）。保存请求中若规范化后重复 → 400。
- 校验顺序（每个目录独立，收集全部错误后一次返回）：
  1. 空字符串/非字符串 → `empty_path` / `invalid_type`；
  2. 规范化后重复 → `duplicate_source`；
  3. 危险目录检查（基于 `Path(path).resolve(strict=False)`；解析异常按无效路径处理）；
  4. `os.path.isdir` 不存在 → `not_found`，存在但不是目录 → `not_directory`；
  5. `os.scandir(path)` 打开并关闭一次，捕获 `OSError/PermissionError` → `unreadable`。
- 危险目录定义（任一命中即拒绝，`reason='forbidden_path'`，`message` 说明具体原因类别：磁盘/共享根目录、程序目录或上级目录、程序目录内部目录）：
  - 盘符根（`C:\\`、`D:\\`）或 UNC 共享根（`\\\\server\\share`）：解析后 `parent == self` 或没有常规父目录层级；
  - 等于程序根目录，或是程序根目录的任意祖先目录（因为项目位于 `C:\\Users\\PC\\Desktop\\采购合同下单系统`，`Desktop` 会是祖先而被拒绝——提示用户选择专用合同子文件夹）；
  - 位于程序根目录内部（含 `data/`、`templates/`、`backend/` 等）。
  - 使用解析后的真实路径比较，避免 `..`、符号链接/联接点绕过。手工写进 `config/本机.json` 的危险路径不在读取/扫描时主动破坏；用户一旦在页面点保存，全部行按同一规则校验。
- 注意：`backend/core/store.py` 的扫描本身仍保持"对配置里的路径逐项 `os.path.isdir`，缺失记入 `不可用目录`"的容错语义；严格拒绝只发生在页面保存入口。已保存目录后续失效仍能显示、允许移除。

### D3 配置写盘、保留字段与即时生效

- 写盘服务 `save_contract_sources(current_config: LocalConfig, sources: list[str]) -> LocalConfig`：
  1. 加模块级互斥锁，串行化保存；
  2. 若 `legacy` 同步状态为 `running` → 抛 `ApiError(409, 'sync_in_progress', '正在更新合同，请稍后再修改合同目录')`（后端边界也强制，不只靠前端禁用）；
  3. 规范化 + 校验全部条目，有错即抛 400（不写盘、不改内存）；
  4. 读取 `current_config.path` 对应磁盘文件原始 JSON：不存在/解析失败/顶层非 dict/`contract_sources` 键缺失或非 list → 抛 `ApiError(409 或 400, 'config_invalid', '配置文件异常，无法保存合同目录：...')`，不覆盖；
  5. 仅把 `raw['contract_sources']` 替换为规范化列表，保留其它键（含未知键）与值；`json.dumps(raw, ensure_ascii=False, indent=2)`（沿用现有文件风格）写入同目录唯一临时文件（`本机.json.<pid>.<uuid>.tmp`），`flush` + `os.replace` 原子替换；失败时清理临时文件并返回错误，磁盘原文件与内存不变；
  6. 不生成 `.bak`，路径不在 `data/` 下，不触发 `path_guard` 写白名单；
  7. 返回 `dataclasses.replace(current_config, contract_sources=tuple(normalized))`（保留 `path`/machine/port/channel 等）。
- 控制器在服务成功后：`app.state.config = new_config`；调用 `store.set_contract_sources(new_config.contract_sources)`（内部清空待导入扫描缓存）；随后 `GET /api/health`、`/api/system/info`、`/api/contract_status` 立即使用新目录。若未来有其它组件缓存 `config`，统一通过 `app.state.config` 读取。
- 并发/原子性：单实例本机应用；锁只覆盖保存临界区。外部编辑器在运行期间改坏文件导致的失败按第 4 步提示，不尝试“修复”或静默覆盖。

### D4 Windows 原生文件夹选择框

- 用 `ctypes` 直接调用 Win32/COM，不依赖 tkinter 或 PowerShell（避免执行策略与额外进程）。
- 实现要点（`backend/services/folder_picker.py`）：
  - 在请求线程执行 `ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE)`，`finally` 中 `CoUninitialize`（`SHBrowseForFolderW` + `BIF_NEWDIALOGSTYLE` 要求 STA 与消息循环，模态对话框自带循环）。
  - `user32.GetForegroundWindow()` 取当前 Chrome/Edge `--app` 窗口作为 `BROWSEINFOW.hwndOwner`，避免对话框弹到浏览器后面；`ulFlags = BIF_RETURNONLYFSDIRS | BIF_NEWDIALOGSTYLE`；标题「选择合同来源目录」。
  - 初始位置：`BROWSEINFO.lpfn` 回调在 `BFFM_INITIALIZED` 时 `SendMessageW(hwnd, BFFM_SETSELECTIONW, True, initial_path)`；`initial_path` 由服务按「当前行已填且 `isdir` → 最后一个已配置目录（若存在）→ 桌面（`SHGetFolderPathW(CSIDL_DESKTOPDIRECTORY)` 回退 `Path.home()/'Desktop'`）」选取。回调失败不阻断弹窗，仅使用系统默认位置。
  - 选中后 `SHGetPathFromIDListW` 转路径，`CoTaskMemFree` 释放 PIDL；取消返回 `None`；任何异常封装为 `FolderPickerUnavailable` → API 返回错误（如 503，`code='folder_picker_unavailable'`，提示改用输入框）。
  - 进程内互斥锁防止重复弹窗；第二次请求返回 409/明确错误。请求期间 FastAPI 同步端点运行在线程池，会阻塞该工作线程直到用户选择/取消，属本机单用户可接受行为。
- 可测试性：`folder_picker.browse(initial_path) -> Optional[str]` 作为唯一 OS 边界；单测通过 monkeypatch 替换它，不在 CI/单测中弹真实对话框。手工验收覆盖真实弹窗（置顶、取消、初始位置）。

### D5 保存后自动更新与统一「立即更新」

- 后端 `backend/services/legacy.py`：
  - `start_sync()`：先在锁内检查 `SYNC_STATE['state'] != 'running'`（否则返回 `{ok: False, 'error': '正在更新中，请稍候'}`）；调用 `store.clear_pending_cache()` 强制重扫；取 `scan = store.scan_pending_contracts()`；若 `scan.get('未配置')` → 返回 `{ok: False, 'error': '未配置合同目录…'}`；取 `items = scan.get('路径清单') or []`。**不再因 `items` 为空而拒绝**，以空列表启动 `_sync_worker`，返回 `{ok: True, 'total': len(items)}`。
  - `_sync_worker(items)`：对空 `items` 跳过 `合并新合同.py` 子进程循环；仍然执行 `store.clear_pending_cache()`、`_doc_sync()` 与 `store.export_data_js()`；消息组装：若导入消息为空，追加「没有需要导入的新合同」；`_doc_sync()` 返回统计有新增时追加「旧版 .doc 台账 +N 份」；合并失败仍 `ok_all=False` 且整批不提交（沿用既有子进程与 `合并新合同.py` 的全批语义）；最终 `_set_sync(state='done' if ok_all else 'error', ...)`。
  - `_doc_sync()` 改为返回可解析统计（当前 `同步旧版DOC合同.py::sync()` 已返回统计字典，确认包含 `added` 字段），异常仍不使整个更新崩溃，但空配置/配置错误的提示可在消息或日志体现。
- 前端 `useSystem.ts::startSync()`：适配后端 `total=0` 的 `ok: True`；启动后轮询 `/api/sync_status` 直到 `done/error`；`done` 后保留现有 `location.reload()` 行为（数据或 `.doc` 可能已变化，需要刷新过期/统计）。`syncing` 为真时两处「立即更新」按钮和保存/浏览按钮都禁用。
- 保存编排放前端 `DataPage.vue`：
  1. 点击「保存」→ 前端先做本地空列表拦截（至少 1 个目录时按钮才可用）→ `PUT /api/settings/contract-sources`；
  2. 失败（400/409/500）→ 展示逐行错误/全局错误，保留草稿与 dirty 状态，不调用更新；
  3. 成功 → 用响应中的规范化列表更新 `savedSources`/草稿（清除 dirty 与错误标记）→ 立即调用 `startSync()`（不再判断 `pendingInfo.count`；后端负责强制重扫、0 份待导入的完整更新、以及导入失败状态）；
  4. `startSync()` 启动失败或同步 `error` → 显示后端 `error/message`，不清空目录配置（配置已持久化），页面不刷新；用户可再次点「立即更新」。
- 「合同来源目录」卡片新增「立即更新」按钮（与保存按钮并列）；「待导入合同」卡片原按钮保留，二者都调用 `useSystem.startSync()`；禁用条件 `syncing || pendingInfo.unconfigured || 目录草稿为空?`（草稿有未保存修改时按钮仍可按当前已保存配置执行，避免混淆；说明文案可提示先保存）。待导入卡片「立即更新」不再因 `pendingInfo.count<=0` 而禁用。
- 保存无改动时置灰：`dirty = 规范化比较后的草稿列表 !== savedSources`（仅文本 trim 比较或直接行数组差异；提交仍由后端规范化最终值）。

### D6 数据更新页编辑交互与离开保护

- `DataPage.vue` 的「合同来源目录」卡片改为：
  - 标题仍为「合同来源目录」；说明从「只读」改为提示「修改后点击保存立即生效并自动检查更新」；
  - 每个已保存目录一行：文本输入框（可编辑）+「移除」按钮；行内展示状态标签（来自 `pendingInfo.checkedDirs` / `unavailable`：可用/不可用）；新增行追加在末尾；底部「添加目录」/路径输入与「浏览…」按钮；浏览触发 `POST .../pick-directory`（请求期间 `picking=true`，禁保存/添加/浏览并显示等待）；返回路径后做前端规范化/重复检查，合法则追加一行（后端最终再校验）。Q10 约定浏览选中结果**追加到列表末尾**；已存在行通过直接编辑文本或移除修正。
  - 行级错误映射：保存返回 `detail.errors[].index` 对应草稿行，显示红色原因文案与行内错误态；全局错误使用 `ElMessage.error` / 卡片提示。
  - 按钮：「保存」（primary，`disabled = !dirty || syncing || picking || !draft 有 ≥1 非空行`）；「取消」恢复 `savedSources`、清空错误与 dirty。保存成功后列表变为后端规范化结果。
  - 未配置状态（手工把配置置为 `[]`）：保留未配置警告说明，`savedSources=[]`，草稿初始为空，允许添加；保存要求至少一个有效目录。
- 未保存离开保护：
  - 用 `onBeforeRouteLeave`（vue-router）在 `dirty` 时 `ElMessageBox.confirm('目录有未保存的修改，确定离开？', ...)`，取消返回 false，确认后允许离开；保存成功/点击取消清 dirty。
  - `window.addEventListener('beforeunload', handler)`：dirty 时 `event.preventDefault(); event.returnValue = ''`（浏览器原生确认），卸载时移除。
- 类型与客户端：`frontend/src/api/client.ts` 增加 `fetchContractSources()`、`saveContractSources()`、`pickContractDirectory()`（可复用 `postJson`/新增 `putJson`，注意错误响应体包含 `{code,message,detail}`，前端保留结构化错误以便映射行号）；`npm.cmd run gen-types` 由新 OpenAPI 生成 `frontend/src/types/api.d.ts`。
- 提示文案同步：待导入卡片说明补充「更新会扫描全部合同来源目录、导入新合同，并补录旧版 .doc 合同的日期/期限」；若有 0 份待导入且已完成更新，展示后端返回消息「没有需要导入的新合同」。

### D7 旧脚本统一读取配置

- 新增 `scripts/contract_sources.py`（无第三方依赖，供脚本与后端共用）：
  - `get_config_path()`：`os.environ.get('CAIGOU_CONFIG')` 非空则使用，否则 `os.path.join(paths.CONFIG_DIR, '本机.json')`；
  - `load_contract_sources(config_path=None) -> list[str]`：读取并解析 JSON；文件缺失/JSON 损坏/顶层非对象/`contract_sources` 非列表或含空项 → 抛 `ContractSourcesError(中文可读消息)`；`contract_sources: []` 合法返回空列表（调用方按未配置明确提示）。
  - 后端 `backend/config.py` 可在不改变现有校验消息语义的前提下复用此读取/校验（或保持 `load_config` 独立读取，仅共享路径函数）；`backend/services/contract_sources.py` 负责写回。
- 四个脚本改动（显式参数优先级：显式目录 > 配置目录）：
  - `scripts/同步旧版DOC合同.py::_doc_files(paths=None)`：`paths` 非空时仍用显式路径；否则 `load_contract_sources()`，为空/异常 → 明确提示并不扫描（返回 `[]` 或抛出让 `main` 打印后退出）；`sync(paths=None)` 返回统计保持兼容；后端 `_doc_sync()` 调用 `sync(quiet=True)` 即自动读取最新配置（因为每次调用读取磁盘）。
  - `scripts/回填合同期限.py`：`dirs = explicit_dirs_from_argv() or load_contract_sources()`；`--dir=...` 显式参数存在时只扫显式目录；为空/异常时打印原因并返回（dry-run 亦不写库）。保留 `extra_dirs` 解析兼容。
  - `scripts/建立供应商档案.py`：`dirs = sys.argv[1:] or load_contract_sources()`；空/异常打印原因退出；删除写死 `CANDIDATE_DIRS` 的默认作用。
  - `scripts/按合同正文校正供应商名.py`：非选项目录参数优先，否则 `load_contract_sources()`；空/异常打印原因退出；移除写死 `DIRS` 默认作用（可保留常量仅作兼容/参考，但不再使用）。
  - 四个脚本共享同样的错误文案风格：未配置 `[]` → 「未配置合同目录，请在 config/本机.json 的 contract_sources 中填写至少一个合同目录。」；缺失/损坏 → 直接展示原因；**不得回退** `_candidate_contract_dirs()` 的桌面路径或索引推导路径。
- `scripts/sqlite_store.py` 与 `backend/core/store.py`：保留 `_candidate_contract_dirs()`（仅用于 `set_contract_sources(None)` 的旧行为与测试 fallback），但所有生产调用方不再依赖它；如 `store.py` 有目录相关修正，两边同步并保持 `contract_parser.py`/`_工具_生成数据库.py` 逐字节相同的约束（本次不改解析器）。
- P0 销账：实现完成后把 `docs/已知缺陷.md` 的 P0 条目标记为已修（注明核对日期与验收证据），`docs/待建能力.md` 中「系统内修改合同来源目录」移除或标为已完成，`docs/系统全景.md` 的数据流/目录说明同步更新。

### D8 测试与回退

- 后端单测新增（使用临时配置文件与临时目录，通过现有 `asgi_client` 或直接调用服务）：
  - 规范化（引号/空格/`~`/`%VAR%`、大小写去重）与逐项校验（不存在/非目录/不可读/空项）；
  - 危险目录拦截：盘符根、程序目录、程序目录祖先、程序目录子目录（含 `templates/`、`data/`）、`..`/软链接解析；
  - 写回：保留其它字段与未知字段、2 空格缩进 UTF-8、无 `.bak`、原子替换；`CAIGOU_CONFIG` 指定路径写回；文件缺失/坏 JSON/顶层非对象/`contract_sources` 非列表拒绝且不覆盖；写失败不改内存；
  - 即时生效：保存后 `/api/health`、`/api/system/info`、`/api/contract_status` 的目录数与扫描结果更新；`/data` 不写；
  - 同步：0 份待导入触发成功并执行 `.doc` 补录（mock `_doc_sync`/子进程避免真实写库）、重复触发 409、未配置 400、导入失败状态 `error` 且目录配置不回滚；
  - 选择框接口：monkeypatch `folder_picker.browse` 验证选中/取消/异常/初始路径选择与并发互斥；
  - 旧脚本：四个脚本在无显式参数时读取配置、显式参数优先、空配置/缺失/损坏不回退且给出提示（用临时配置与临时目录，不碰真实 DB 或复制 DB 后测）。
  - 回归：`runtime\\python.exe -m unittest discover -s backend/tests -p "test_*.py" -v` 全绿（含快照基线；本次不修改解析口径，若 `store.py` 改动需确认基线不变）。
- 前端：`npm.cmd run typecheck`、`npm.cmd run build`（更新 `frontend/dist/` 入库）；e2e 补充数据更新页编辑/校验/离开保护的断言，**使用独立测试服务实例/临时配置文件（`CAIGOU_CONFIG`）与临时合同目录**，避免改动本机真实 `config/本机.json` 或触发真实导入；真实系统文件夹选择框只做手工验收（e2e 中通过浏览按钮的错误/禁用态或后端替身覆盖）。
- 回退：改动全部在 git 工作区，可整包回退；数据库无迁移、无结构变化；用户已保存的 `contract_sources` 仍是旧版兼容的字符串数组，回退代码后旧版可继续读取。

## Risks / Trade-offs

- **原生对话框依赖交互式桌面与 STA**：在无桌面会话/远程服务环境下弹窗可能失败 → 失败时返回可读错误并引导用户手输/粘贴；单测完全用替身，实现后在本机手工验证弹窗置顶、取消与初始位置。`SHBrowseForFolderW` 为经典样式（新样式可调整 `BIF_NEWDIALOGSTYLE`），若本机实测无法置顶需调整 owner 获取或改用 `IFileOpenDialog`（实现成本更高，先按简单方案验证）。
- **弹窗期间阻塞一个请求线程**：FastAPI 同步端点在线程池执行，单用户本机可接受；用进程内互斥锁防止重复弹窗并清理锁状态，避免永久占用。
- **错误响应不返回绝对路径**：为满足 `backend-api` 既有约束，校验错误只返回行下标与原因；前端必须用下标映射草稿行并保持行顺序与提交顺序一致（保存 payload 按草稿顺序发送），否则会错位。设计为前端提交前不排序、后端按索引返回。
- **危险目录判断的边界**：项目在桌面上导致不能选择整个桌面；用户若确实把合同直接放在桌面需要建子文件夹。用 `resolve()` 处理 `..`/符号链接；若 Windows 盘符根/UNC 根判断不完整，测试覆盖 `C:\\`、`D:\\`、`\\\\server\\share`、项目祖先/子目录。
- **保存时外部编辑配置文件并发**：保存前重读磁盘并只替换 `contract_sources`，保留外部对其它字段的修改；若外部同时改 `contract_sources` 或写坏文件，可能返回错误要求用户处理，不会静默覆盖坏文件。
- **0 份待导入仍完整更新的耗时**：每次保存目录都会扫描目录并执行 `.doc` 补录与数据导出，目录很大时会有可感知等待；沿用同步进度展示，按钮在同步中禁用防重复；如未来性能问题可再给 `.doc` 扫描加缓存，本次不引入额外状态。
- **e2e 误触真实配置**：若直接在真实实例上测试保存目录会改用户配置并自动导入 → 强制 e2e 使用临时 `CAIGOU_CONFIG` 与临时目录；默认现有 e2e 需检查是否依赖真实配置。
- **规格与既有未实现条目**：`runtime-layout` 原「合同来源按机器配置」中的首次探测候选目录、每目录待导入份数在现状与新方案中都不存在，本次 MODIFIED 要求按实际方案对齐，避免归档后出现无法验收的条目。

## Migration Plan

1. 按 D1–D7 实施后，先跑后端单测与快照回归，再构建前端并跑 e2e（临时配置实例）。
2. 文档同步：更新主 specs（在归档时由 OpenSpec 合并）、`docs/已知缺陷.md`、`docs/待建能力.md`、`docs/系统全景.md`、当日记忆日志。
3. 无数据库迁移。上线后用户首次在页面保存目录时才会写 `config/本机.json`；如需回退，`git` 回退代码即可，已写入的 `contract_sources` 仍可被旧版本读取。
