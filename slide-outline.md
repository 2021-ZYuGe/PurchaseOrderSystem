# Slide Outline

## Meta
- Topic: 采购下单系统使用教程 —— 教新同事用四步完成一次下单并导出合同
- Scenario: 内部培训 / 新人上手（采购、供应链、行政）
- Content Source: provided（系统实际页面 web/index.html、contract.html、app.js 与工具脚本）
- Research: skip — 内容全部来自系统本身，无需外部资料
- Style: 「系统蓝 + 留白」简洁风 — 以系统自身的 #1A5FB4 品牌蓝为主色，浅蓝灰底 + 大量留白，深蓝封面/封底做节奏对比；无衬线中文大字，圆角白卡承载内容，细线网格做装饰；不使用花哨渐变与多余图标
- Slide Count: 11
- Generated At: 2026-11-11T17:00:00+08:00

## Source Materials
- web/index.html：下单主页，头部副标题「选供应商 → 选产品 → 填单价数量 → 自动算总价 → 导出合同」，三步卡片（供应商 / 产品 / 付款方式）+ 汇总区，两个导出按钮
- web/contract.html：主合同页，续签 / 首次签约，三种合同类型（一次性发货批采、一件代发、单次简易版），六步表单
- web/app.js：模糊搜索、合同状态提示（数据库更新日期 / 待导入数量 / 立即更新）、付款门槛逻辑、Word 生成
- 根目录 bat：启动网页版、关闭系统、扫描合同并更新数据库、一键自检清理、重建快捷方式
- 记忆要点：预付款起订金额默认 70000 元；右上角显示「● 新版 日期 · 文件夹名」；同一台电脑只跑一份实例

## Slide-by-Slide Outline
1. **Slide 1 — Cover** — 采购下单系统 · 使用教程：四步完成一次下单 | Layout hint: L02 | Image provided: no（AI 生成抽象背景）| Chart: no
2. **Slide 2 — Why** — 把「翻旧合同、抄价格、改格式」交给系统 | Layout hint: L07 三柱 | Image: no | Chart: no
3. **Slide 3 — Process map** — 日常下单只有四步：选供应商 → 选产品 → 付款 → 导出 | Layout hint: L13 | Image: no | Chart: no
4. **Slide 4 — Getting started** — 第一次用：双击桌面图标，浏览器自己打开 | Layout hint: L05 | Image: no（界面示意）| Chart: no
5. **Slide 5 — Step 1** — 第 1 步：输入供应商名字，选中它 | Layout hint: L05 | Image: no | Chart: no
6. **Slide 6 — Step 2** — 第 2 步：搜产品，填单价和数量 | Layout hint: L06 | Image: no | Chart: no
7. **Slide 7 — Step 3** — 第 3 步：选付款方式，有金额门槛 | Layout hint: L05 | Image: no | Chart: no
8. **Slide 8 — Step 4** — 第 4 步：核对总额，导出 Word | Layout hint: L06 | Image: no | Chart: no
9. **Slide 9 — Main contract** — 首次合作或合同到期：先签主合同 | Layout hint: L08 对比 | Image: no | Chart: no
10. **Slide 10 — Data & FAQ** — 数据怎么保持最新 + 卡住了怎么办 | Layout hint: L15 2×2 | Image: no | Chart: no
11. **Slide 11 — Closing** — 记住三件事 | Layout hint: L20 | Image: no（AI 生成抽象背景）| Chart: no

## Visual Rhythm Notes
- 深色强调页：Slide 1（封面）、Slide 11（封底）；Slide 4 用深蓝大色块做第二节奏点
- 无数据图表页（教程类，不放虚构数字）
- Slides are viewed on large screens, often from a distance. Small text is unreadable. Every text element must be sized generously and fill its container space rather than floating in emptiness.
- Slides should feel visually rich and layered, not like text pasted on rectangles. Decorative elements add polish.
