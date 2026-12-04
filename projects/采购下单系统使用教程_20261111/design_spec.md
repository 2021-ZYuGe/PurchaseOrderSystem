<!-- ppt-master-schema: design-spec/v1 -->
# 采购下单系统使用教程 - Design Spec

## I. Project Information

| Item | Value |
| --- | --- |
| Project Name | 采购下单系统使用教程 |
| Canvas Format | ppt169 (1280×720) |
| Page Count | 13 |
| Primary Language | zh-CN |
| Target Audience | 第一次接触这套系统的采购同事：不懂技术，日常靠 Excel 和微信工作，之前靠翻旧合同找价格、复制粘贴改 Word |
| Communication Intent | 教会零基础同事独立走完一次下单和一次主合同签署，重点讲清楚每一步点哪里、看什么、哪里最容易填错；以带着做为主、解释原理为辅 |
| Desired Audience Outcome | 看完能自己打开系统、搜到供应商和产品、算出金额、导出正确的 Word，并知道遇到搜不到、打不开、提示要更新时该点哪里 |
| Core Message / Ask / Action | 下单只有三步：选供应商、选产品、选付款方式；金额和合同由系统自动写好，你只需要核对 |
| Delivery Context | 主要为部门内 20 分钟现场讲解，主讲人带着同事在电脑上跟做；次要为会后单独发给同事的图文手册，可自行翻阅 |
| Artifact Afterlife | 作为新同事入职培训材料和日常查阅手册长期留存，也可打印贴在工位 |
| Reading Mode | balanced |
| Content Strategy | 均衡改写：把系统实际行为重组成「照做」顺序，不引入系统之外的事实；界面文字与真实按钮名逐字对齐 |
| Design Style | 步骤手册：swiss-minimal 栅格 + 1 px 线框界面示意 + 唯一主色标记 |
| AI Image Acquisition Path | not applicable (image_usage: none) |
| Generation Mode | continuous |
| Spec Refinement | disabled |
| Speaker Notes | enabled — 最终 Stage-2 主动值 true（默认 true） |
| Custom Animations | disabled — 用户明确要求不需要动画 |
| Narration Audio | disabled — final Stage-2 proactive value false |
| Created Date | 2026-11-11 |

## II. Canvas Specification

| Property | Value |
| --- | --- |
| Format | ppt169 |
| Dimensions | 1280 × 720 |
| viewBox | `0 0 1280 720` |
| Margins | 左右 72，上 56，下 48 |
| Content Area | 1136 × 616 |

## III. Visual Theme

### Theme Style

- **Mode**: custom
- **Mode References**: instructional
- **Mode Behavior**: 以 instructional 为唯一骨架：每页只推进一个动作，标题用动词开头（选供应商、填数量、导出清单），页内固定「为什么 / 点哪里 / 容易错」三段，章节页用大号数字重置节奏；不铺垫背景，不在操作页讲原理。
- **Visual style**: custom
- **Visual Style References**: swiss-minimal
- **Visual Style Behavior**: 由 swiss-minimal 负责精确栅格与克制：12 栏对齐、细发丝分隔线、近乎无圆角、无投影、留白占到版面的三分之一；界面示意只用 1 px 描边线框，当前要点的位置用唯一的主色实心标记，金额用强调橙，其余全是黑白灰。装饰只用来标记「第几步」和「看这里」。
- **Theme**: 一本钳在投影和打印之间的操作手册——版面像说明书，图是照着屏幕画的线稿
- **Tone**: 冷静、准确、不居高临下；语气像老同事在旁边指屏幕

### Color Scheme

| Role | HEX | Purpose |
| --- | --- | --- |
| Background | #FFFFFF | 全部页面底色，打印不失真 |
| Secondary background | #F4F6F8 | 界面示意的底、代码块式的对照区、表格斑马行 |
| Primary | #1A5FB4 | 与系统界面同源的蓝：步骤编号、当前要点标记、链接式文字 |
| Accent | #D84315 | 只用于金额与「注意」——全场唯一的暖色 |
| Secondary accent | #1E8E3E | 只用于「已具备 / 可以放心」状态（绿色提示卡） |
| Body text | #1F2329 | 正文、界面示意中的字 |
| Secondary text | #6B7684 | 说明、注解、脚注、界面里的次要标签 |
| Divider | #E2E7EE | 发丝分隔线、界面框线、表格线 |
| Warning | #B26A00 | 黄色提示卡状态（有合同但缺签约日期） |

## IV. Typography System

### Font Plan

| Role | Character (Reference) | Primary | English if non-English | Fallback tail |
| --- | --- | --- | --- | --- |
| Title | 中性无衬线，靠字重与字号建立层级 | Microsoft YaHei | Arial | sans-serif |
| Body | 同族，常规字重，长句易读 | Microsoft YaHei | Arial | sans-serif |
| Annotation | 同族，小一号，用于界面标注与易错提醒 | Microsoft YaHei | Arial | sans-serif |
| Display | 同族，展示级字号，只用于封面主标题与章节序号 | Microsoft YaHei | Arial | sans-serif |

- **Title stack**: Microsoft YaHei, Arial, sans-serif
- **Body stack**: Microsoft YaHei, Arial, sans-serif
- **Annotation stack**: Microsoft YaHei, Arial, sans-serif
- **Display stack**: Microsoft YaHei, Arial, sans-serif
- **Role rationale**: 封面主标题与章节序号需要高于 title 锚点的展示级字号，故在 §IX 编写期增列 display 角色，字号 72。

### Font Size Hierarchy

| Purpose | Anchor Size (px) |
| --- | ---: |
| Body | 24 |
| Title | 42 |
| Subtitle | 32 |
| Annotation | 18 |
| Display | 72 |

## V. Layout Principles

### Deck-wide Direction

- **Hierarchy direction**: 先看到「这一步做什么」的动词标题，再看到界面示意里被蓝色标出的那一个点，最后才是两句说明；眼睛路径始终是从左上到右下
- **Composition tendency**: 左侧一条窄编号/标签栏，右侧主内容区；操作页固定「标题 + 大图示意 + 三点说明」；对照页用等分横条；章节页只有一个巨大数字加一行字
- **Cross-page continuity**: 每页左上角固定一枚「第 N 步 / 共三步」的小标签，右下角固定页码；界面示意沿用同一套线框语法（外框 1 px、输入框圆角 4 px、按钮实心主色）
- **Spacing posture**: 开；留白至少占版面三分之一，信息密度靠分隔线而不是靠填满
- **Spacing anchors**: 页边距 72；块间距 32；栏间距 24；圆角 4；正文行高 40

## VI. Icon Usage Specification

- **Primary bundled library**: tabler-outline
- **Stroke Width**: 2

| Icon Path | Suitable Scenarios |
| --- | --- |
| tabler-outline/search | 搜索供应商、搜索产品 |
| tabler-outline/check | 已完成、核对通过 |
| tabler-outline/alert-triangle | 容易错、需要先确认 |
| tabler-outline/refresh | 立即更新、重新加载 |
| tabler-outline/download | 导出 Word |
| tabler-outline/file-text | 合同、订购清单 |
| tabler-outline/photo | 产品图片 |
| tabler-outline/credit-card | 付款方式 |
| tabler-outline/help-circle | 常见问题 |
| tabler-outline/power | 打开 / 关闭系统 |
| tabler-outline/list-numbers | 主合同六步 |
| tabler-outline/calendar | 签约日期 |

## VIII. Image Resource List

| Filename | Dimensions | Ratio | Purpose | Type | Image pattern | Crop Policy | Acquire Via | Status | Reference | text_policy | page_role |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## IX. Content Outline

### Part 1: 先看懂它（P01–P03）

#### Slide 01 - 封面

- **Audience move**: 从「又要学一套新东西」→「只是换个地方点鼠标」
- **Relationships**: order（打开 → 选供应商 → 选产品 → 付款 → 导出，一条线贯穿全篇）
- **Composition**: 左侧大字标题，右侧一条竖向五步轨道；无副标题堆叠
- **Title**: 采购下单系统 · 上手教程
- **Core message**: 跟着做一遍就会，不用记流程
- **Content**: 标题「采购下单系统 / 上手教程」；一行副标题「从选供应商到导出 Word，跟着做一遍就会」；右侧五步轨道：打开系统 / 选供应商 / 选产品 / 选付款方式 / 导出 Word

#### Slide 02 - 怎么打开、怎么关

- **Audience move**: 从「不知道从哪进」→「知道双击快捷方式进、关网页就退出」
- **Relationships**: contrast（打开 / 关闭两条并列动作）
- **Composition**: 左侧两条动作（图标 + 大字 + 一行说明），右侧浏览器示意
- **Title**: 怎么打开、怎么关
- **Core message**: 打开＝双击桌面快捷方式；关闭＝直接关掉网页
- **Content**: 打开｜双击桌面上的快捷方式；关闭｜直接关掉网页就行

#### Slide 03 - 一整页只有三块

- **Audience move**: 从「页面上一堆框」→「知道从上往下三步」
- **Relationships**: order（第 1 步 → 第 2 步 → 第 3 步 → 汇总）
- **Composition**: 右侧整页线框示意，左侧四条编号注记（不含标题栏）
- **Title**: 一整页只有三块
- **Core message**: 页面顺序就是操作顺序
- **Content**: 01 选供应商｜一个输入框，选中后出现提示卡；02 选产品｜选中供应商之后才出现；03 付款方式｜有产品之后才出现；04 底部总额条｜清空、导出主体合同、导出清单

### Part 2: 下单三步（P04–P08）

#### Slide 04 - 打两个字，选中它

- **Audience move**: 从「知道要选供应商」→「知道必须点下拉里那一条」
- **Relationships**: order（输入 → 点选 → 右侧确认卡出现）
- **Composition**: 左侧搜索下拉放大，右侧选中卡片与「选错了会怎样」
- **Title**: 打两个字，选中它
- **Core message**: 打字只是筛选，点下拉里那一条才算选上
- **Content**: 输入框只负责筛选，点下拉里那一条才算真的选上；右侧出现蓝底卡片＝选成功；选错了，后面的产品、历史价、合同日期全跟着错

#### Slide 05 - 供应商下面那张卡，看颜色就够了

- **Audience move**: 从「不知道该不该再签合同」→「看颜色就知道走哪条路」
- **Relationships**: contrast（三种状态互斥）
- **Composition**: 三行通栏，色条 + 图标 + 大标题 + 一行结论
- **Title**: 供应商下面那张卡，看颜色就够了
- **Core message**: 绿＝照常下单、黄＝先确认日期、蓝＝月结不用签
- **Content**: 绿｜已有主合同 → 只出《产品订购清单》，不用再签；黄｜有合同但没识别到签约日期 → 日期会留空，先确认；蓝｜月结供应商 → 不用签，照常下单

#### Slide 06 - 一个搜索框，能搜名字、别名和规格

- **Audience move**: 从「怕搜不到、怕手打」→「知道怎么搜、只改两格」
- **Relationships**: order（搜索 → 加入表格 → 只改两格）
- **Composition**: 上方搜索结果，右侧三行「已经填好的」，下方表格切片
- **Title**: 一个搜索框，能搜名字、别名和规格
- **Core message**: 表格里大多已填好，只改单价和数量
- **Content**: 产品名、别名、规格都能搜；已填好：产品图片 / 规格与上次成交价 / 默认备注；只改这两格：单价、数量

#### Slide 07 - 7 万以下只能全款

- **Audience move**: 从「为什么选项点不动」→「知道有一条线，而且能改」
- **Relationships**: contrast（低于 / 达到两条路径），link（金额 → 可选方式）
- **Composition**: 全宽金额轴，中线标 70,000，两侧各写一种结果
- **Title**: 7 万以下只能全款
- **Core message**: 这条线决定能选几种付款方式，且可以自己改
- **Content**: 预付款起订金额 70,000；低于｜只能全额付款，30%/50% 是灰的；达到｜可选预付，页面直接算出金额；这条线在第 3 步顶部可直接改

#### Slide 08 - 两个导出按钮，别点错

- **Audience move**: 从「两个按钮长得像」→「知道日常只点左边」
- **Relationships**: contrast（两个导出按钮的适用场景）
- **Composition**: 上方橙色总额条，下方两个按钮卡片对照
- **Title**: 两个导出按钮，别点错
- **Core message**: 日常开单点「导出订购清单」
- **Content**: 导出订购清单（日常下单）｜日常开单就用它；导出主体合同（需签时用）｜首次合作、合同到期才用；文件在浏览器下载文件夹

### Part 3: 主合同（P09–P10）

#### Slide 09 - 只有两种情况要签新合同

- **Audience move**: 从「每次下单都担心要不要签」→「大部分时候不用进这页」
- **Relationships**: contrast（需要 / 不需要），link（入口位置）
- **Composition**: 左两条条件，右侧入口按钮与灰色「其余情况」
- **Title**: 只有两种情况要签新合同
- **Core message**: 首次合作、到期重签才签，其余不用
- **Content**: 01 这家第一次合作；02 上一份合同到期了；入口在下单页右上角；其余情况：不用进这个页面（已有主合同、月结供应商都算）

### Part 4: 核对与收尾（P11–P13）

#### Slide 10 - 进来之后，从上往下填四块

- **Audience move**: 从「知道什么时候要签」→「知道进来之后每一块填什么」
- **Relationships**: order（①先选情况 → ②合同类型 → ③乙方信息 → ④甲方与条款 → 底部生成）
- **Composition**: 左侧四条编号注记，右侧主合同页线框示意，引线对准对应区块
- **Title**: 进来之后，从上往下填四块
- **Core message**: 只有乙方信息要手打，其余三块都是选一下或已经填好
- **Content**: 01 先选情况｜续签自动带回，首次手填一次；02 合同类型｜一次性发货、一件代发、单次简易版；03 乙方信息｜名称、对公账号、开户行；04 甲方与条款｜已预填，可临时改；底部按钮｜生成合同 Word

#### Slide 11 - 生成后，核对这六处

- **Audience move**: 从「生成完就直接发」→「发之前扫一遍六处」
- **Relationships**: membership（同一份 Word 里的六个位置），order（从上到下）
- **Composition**: 左侧合同页缩略与六个红点，右侧六条对应清单
- **Title**: 生成后，核对这六处
- **Core message**: 系统把字填好了，填对没有要你看一眼
- **Content**: 1 公司全称；2 统一社会信用代码；3 对公账号与开户行；4 税率 13%；5 金额，数字与大写要一致；6 签约日期

#### Slide 12 - 六个最常被问到的

- **Audience move**: 从「出点状况就找人」→「先自己对一下这六条」
- **Relationships**: membership（六类问题并列），contrast（现象 / 处理）
- **Composition**: 2×3 六格，每格上问题、下一行答案
- **Title**: 六个最常被问到的
- **Core message**: 六种小状况都能自己解决
- **Content**: 双击图标没反应｜再双击一次启动程序；提示「网页预览模式」｜用启动脚本重新打开；搜不到供应商｜去主合同页首次签约；搜不到产品｜换个名字或规格再搜；找不到下载的 Word｜在浏览器下载文件夹；金额对不上｜改数量就会重算

#### Slide 13 - 接下来的优化

- **Audience move**: 从「这就算用完了」→「知道后面还会变好，也愿意继续提意见」
- **Relationships**: order（四项优化的排列）
- **Composition**: 四条通栏，编号 + 大字，发丝线分隔
- **Title**: 接下来的优化
- **Core message**: 四件事已经在计划里
- **Content**: 01 优化界面；02 加上合同倒计时；03 优化合同导入功能；04 合并易快报合同导出功能

## X. Speaker Notes Requirements

- **Generation**: enabled
- **Filename**: match each SVG filename under `notes/`
- **Content**: 每页一条主讲提示：这一页要让听众看到什么、按哪个按钮、常见的手误是什么；不重复页面上的字，只补「为什么」和「现场演示时可以顺手点一下哪里」
- **Total duration**: 约 17 分钟（13 页，操作页每页 1.5 分钟，其余 30–60 秒）
- **Notes style**: conversational
- **Presentation purpose**: 教会零基础同事独立走完一次下单和一次主合同签署，重点讲清楚每一步点哪里、看什么、哪里最容易填错
