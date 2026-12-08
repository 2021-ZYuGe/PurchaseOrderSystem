# web-next/

重构后的前端，前后端分离中的“前端”。纯静态文件，只通过 HTTP 调用 `backend/` 的 JSON 接口。

当前状态（2026-12-04）：
- 类型契约已打通（阶段 2 · 3.7）：`npm.cmd run gen-types` 从后端 OpenAPI 生成 `src/types/api.d.ts`（唯一事实来源是 `程序/backend` 的 Pydantic 模型；脚本会自动到 `程序/` 下找 backend 与运行环境）；`npm.cmd run typecheck` 做类型检查；`src/check.ts` 引用 `Product.name`，字段改名后 `tsc` 会立刻报错。
- **TypeScript 必须钉 5.x**：npm 默认装到 7.0.2（原生实现），openapi-typescript 7 调 TS 的 JS API 会崩（`ts.factory` undefined）。当前 5.9.3。
- Node：本机 `D:\nodejs`（v26.13.1 / npm 11.20.0）；PowerShell 里用 `npm.cmd`。
- 页面还没开始，阶段 3 才做 Vue 3 + Vite + TS + Element Plus。
- 4.1 已完成：两页骨架（hash 路由 `/` 下单、`/contract` 合同）。`npm.cmd run build` 产出 `dist/`；后端设 `CAIGOU_STATIC_DIR=<项目根>\web-next\dist` 即可托管新版（默认仍托管旧 `程序/web/`，两种前端并存）。
- 4.2 已完成：下单页（供应商 / 产品搜索、加行与编辑、付款门槛、汇总 / 甲方 / 送货、导出清单）。导出模块 `src/order/docx.ts` 从旧 `web/app.js` 的 DocxBuilder 移植，新旧导出 docx 逐字节相同。合同提示卡 / 到期面板 / 自动预选 / 下单页主体合同导出尚未迁入（见 tasks 4.3/4.4）。
- 4.3 已完成：合同页（续签 / 首次签约、三种类型、必填校验、生成合同 / 信息收集表 / 存档案）与到期面板（分档筛选、手工登记 / 撤销），入口徽标与横幅在下单页。合同文本与旧页一致。下单页合同提示卡 / 甲方分行 / 自动预选留给 4.4。
- 4.4 已完成：下单页主合同状态卡（甲方分行、期限与剩余天数）、甲方分组提示、自动预选、导出跟随甲方、换供应商确认 / 取消 / 清空。与旧页逐项对比一致。
- 4.5 已完成：下单页草稿自动保存（`localStorage.orderDraft_v1`，刷新不丢供应商 / 产品行 / 甲方 / 地址）；主体合同导出按钮（`buildMainContractDoc`，与旧页逐字节相同）；合同页覆盖式切换先确认。
- 4.6 已完成：`_e2e/main_flow.js` 对新旧两版各跑一遍主干流程，结果与导出文件一致（订购清单 / 主体合同逐字节相同，合同文本一致）。
- 6.1 已切换：`npm.cmd run build` 后把 `dist/*` 复制到 `程序/web/`，后端默认托管新 UI；旧页已归档。当前快捷方式入口为 `程序/start_backend.bat`（Chrome/Edge `--app` 独立窗口）。

规划内容：
- Vue 3 + Vite + TypeScript + Element Plus
- 页面：下单 / 供应商与合同 / 产品库 / 订单历史 / 数据体检
- 构建产物输出到 `dist/`，由后端作为静态目录托管（仍是双击一个 bat 启动，不跑两个服务）

旧前端 `web/` 在重构期间保持可用，不删除、不修改。
详细方案见 `docs/重构方案.md`。
