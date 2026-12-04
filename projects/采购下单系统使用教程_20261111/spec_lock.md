<!-- ppt-master-schema: spec-lock/v1 -->
# Execution Lock

## canvas
- viewBox: 0 0 1280 720
- format: PPT 16:9

## communication
- primary_language: zh-CN
- audience: 第一次接触本系统的采购同事，不懂技术，日常靠 Excel 和微信工作
- objective: 让零基础同事能独立完成一次下单与一次主合同签署，并知道每一步点哪里、哪里容易填错
- core_message: 下单只有三步：选供应商、选产品、选付款方式；金额和合同由系统生成，你只负责核对
- consumption_mode: balanced

## mode
- mode: custom
- mode_references: instructional
- mode_behavior: 以 instructional 为唯一骨架：每页只推进一个动作，标题用动词开头，页内固定「为什么 / 点哪里 / 容易错」三段，章节页用大号数字重置节奏；不铺垫背景，不在操作页讲原理。

## visual_style
- visual_style: custom
- visual_style_references: swiss-minimal
- visual_style_behavior: 由 swiss-minimal 负责精确栅格与克制：12 栏对齐、细发丝分隔线、近乎无圆角、无投影、留白占到版面的三分之一；界面示意只用 1 px 描边线框，当前要点的位置用唯一的主色实心标记，金额用强调橙，其余全是黑白灰。装饰只用来标记「第几步」和「看这里」。

## colors
- background: #FFFFFF
- secondary_bg: #F4F6F8
- primary: #1A5FB4
- accent: #D84315
- secondary_accent: #1E8E3E
- body_text: #1F2329
- secondary_text: #6B7684
- divider: #E2E7EE
- warning: #B26A00

## typography
- font_family: Microsoft YaHei, Arial, sans-serif
- title_family: Microsoft YaHei, Arial, sans-serif
- body_family: Microsoft YaHei, Arial, sans-serif
- display_family: Microsoft YaHei, Arial, sans-serif
- body: 24
- title: 42
- subtitle: 32
- annotation: 18
- display: 72

## icons
- library: tabler-outline
- stroke_width: 2
- inventory: tabler-outline/search, tabler-outline/check, tabler-outline/alert-triangle, tabler-outline/refresh, tabler-outline/download, tabler-outline/file-text, tabler-outline/photo, tabler-outline/credit-card, tabler-outline/help-circle, tabler-outline/power, tabler-outline/list-numbers, tabler-outline/calendar

## page_rhythm
- P01: anchor
- P02: breathing
- P03: dense
- P04: dense
- P05: dense
- P06: dense
- P07: breathing
- P08: dense
- P09: breathing
- P10: dense
- P11: dense
- P12: dense
- P13: anchor

## pptx_structure
- mode: flat

## forbidden
- `mask`, `<style>`, `class`, external CSS, `<foreignObject>`, `textPath`, `@font-face`, `<animate*>`, `<set>`, `<script>` / event attributes, `<iframe>`
- HTML named entities in text; write typography as raw Unicode and escape XML reserved characters
- 不需要动画 (user)
- 不需要高深的术语 (user)
