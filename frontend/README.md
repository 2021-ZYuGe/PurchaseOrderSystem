# frontend/

重构后的前端，前后端分离中的“前端”。纯静态文件，只通过 HTTP 调用 `backend/` 的 JSON 接口。

当前状态（2026-12-04）：
- 类型契约已打通（阶段 2 · 3.7）：`npm.cmd run gen-types` 从后端 OpenAPI 生成 `src/types/api.d.ts`（唯一事实来源是 `backend/` 的 Pydantic 模型；脚本会自动到 项目根下找 backend 与 runtime）；`npm.cmd run typecheck` 做类型检查；`src/check.ts` 引用 `Product.name`，字段改名后 `tsc` 会立刻报错。
- **TypeScript 必须钉 5.x**：npm 默认装到 7.0.2（原生实现），openapi-typescript 7 调 TS 的 JS API 会崩（`ts.factory` undefined）。当前 5.9.3。
- Node：本机 `D:\nodejs`（v26.13.1 / npm 11.20.0）；PowerShell 里用 `npm.cmd`。
- 页面还没开始，阶段 3 才做 Vue 3 + Vite + TS + Element Plus。
- 4.1 已完成：两页骨架（hash 路由 `/` 下单、`/contract` 合同）。`npm.cmd run build` 产出 `dist/`；后端默认就托管 `frontend/dist`（`CAIGOU_STATIC_DIR` 可覆盖）。
- 4.2 已完成：下单页（供应商 / 产品搜索、加行与编辑、付款门槛、汇总 / 甲方 / 送货、导出清单）。导出模块 `src/order/docx.ts` 从旧 `web/app.js` 的 DocxBuilder 移植，新旧导出 docx 逐字节相同。合同提示卡 / 到期面板 / 自动预选 / 下单页主体合同导出尚未迁入（见 tasks 4.3/4.4）。
- 4.3 已完成：合同页（续签 / 首次签约、三种类型、必填校验、生成合同 / 信息收集表 / 存档案）与到期面板（分档筛选、手工登记 / 撤销），入口徽标与横幅在下单页。合同文本与旧页一致。下单页合同提示卡 / 甲方分行 / 自动预选留给 4.4。
- 4.4 已完成：下单页主合同状态卡（甲方分行、期限与剩余天数）、甲方分组提示、自动预选、导出跟随甲方、换供应商确认 / 取消 / 清空。与旧页逐项对比一致。
- 4.5 已完成：下单页草稿自动保存（`localStorage.orderDraft_v1`，刷新不丢供应商 / 产品行 / 甲方 / 地址）；主体合同导出按钮（`buildMainContractDoc`，与旧页逐字节相同）；合同页覆盖式切换先确认。**2026-12-08 调整：重新启动系统后不恢复草稿，供应商置空；刷新 / 一键更新仍在同一后端进程内，照旧恢复（靠 `/api/system/info` 的 `boot_id` 判断）。**
- 4.6 已完成：`_e2e/main_flow.js` 对新旧两版各跑一遍主干流程，结果与导出文件一致（订购清单 / 主体合同逐字节相同，合同文本一致）。
- 6.1 已切换：`npm.cmd run build` 产出 `dist/`，后端直接托管它（2026-12-08 目录重排后不再复制到 `static/`）；旧页已归档。当前入口为根目录 `start.bat`（Chrome/Edge `--app` 独立窗口）。
- **`dist/` 必须入库**：同事机器永不装 Node，只接收构建好的产物；缺了它后端没有页面可托管。

规划内容：
- Vue 3 + Vite + TypeScript + Element Plus
- 页面：下单 / 供应商与合同 / 产品库 / 订单历史 / 数据体检
- 构建产物输出到 `dist/`，由后端作为静态目录托管（仍是双击一个 bat 启动，不跑两个服务）

旧前端已归档到 `archive/旧版页面/`，不参与运行。
详细方案见 `docs/重构方案.md`。
