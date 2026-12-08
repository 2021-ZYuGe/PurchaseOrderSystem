# backend-api Specification

## Purpose

定义服务端的组织方式与对外契约：职责如何分层、错误如何表达、接口如何被前端安全消费、在过渡期如何与旧页面共存。

## Requirements

### Requirement: 三层职责分离

服务端 SHALL 按控制器、服务、仓储三层组织。控制器 MUST 只负责解析请求、调用服务、格式化响应，MUST NOT 包含业务规则；服务层 MUST NOT 依赖 HTTP 请求或响应对象；仓储层 MUST NOT 包含业务判断。

业务规则（到期计算、甲方归属、供应商名归一、订单校验）MUST 只存在于服务层或领域核心中的一处。

#### Scenario: 新增一个查询接口
- **WHEN** 新增"按供应商查历史订单"端点
- **THEN** 控制器只做参数解析与响应包装
- **AND** 查询逻辑位于服务或仓储层，可被其它入口复用

#### Scenario: 业务规则重复
- **WHEN** 同一规则（如到期分档）在两个控制器中各写一遍
- **THEN** 视为不符合本要求，必须抽到服务层

### Requirement: 边界校验与统一错误

所有端点 MUST 在入口处校验输入，MUST NOT 信任客户端数据。校验失败 MUST 返回 4xx 与统一错误结构。

错误响应 MUST 为 `{code, message, detail}`：`code` 为稳定的机器可读标识，`message` 为面向用户的中文文案，`detail` 为可选的结构化补充。响应 MUST NOT 包含堆栈、SQL 语句或文件系统绝对路径。

#### Scenario: 缺少必填参数
- **WHEN** 请求缺少 `supplier_name`
- **THEN** 返回 400 与 `{code:"missing_field", message:"请选择供应商"}`
- **AND** 响应体不含堆栈

#### Scenario: 未预期的内部错误
- **WHEN** 服务内部抛出未捕获异常
- **THEN** 返回 500 与通用文案
- **AND** 完整堆栈只写入服务端日志，并与请求 ID 关联

### Requirement: 契约单一来源与前端类型生成

每个端点的请求与响应 MUST 由 Pydantic 模型定义，MUST 可通过 `/openapi.json` 导出完整契约。前端的接口类型 MUST 由该契约生成，MUST NOT 手写维护第二份字段定义。

#### Scenario: 字段重命名
- **WHEN** 后端把 `甲方分组` 改名为 `party_a_groups`
- **THEN** 重新生成前端类型后，引用旧字段的代码在构建时报错

#### Scenario: 契约可读
- **WHEN** 打开 `/docs`
- **THEN** 能看到全部端点、参数说明与可执行的请求示例

### Requirement: 单进程托管前端

交付形态 MUST 为单个服务进程：后端同时提供 JSON 接口与前端静态资源。MUST NOT 要求用户启动两个进程或两个端口。

静态资源 MUST 关闭缓存或使用内容哈希命名，避免升级后浏览器仍使用旧脚本。

#### Scenario: 双击启动
- **WHEN** 用户双击启动快捷方式
- **THEN** 浏览器打开页面并可完成下单
- **AND** 系统中只有一个后台服务进程

#### Scenario: 升级后首次访问
- **WHEN** 程序更新后用户刷新页面
- **THEN** 加载的是新版本前端资源
- **AND** 不出现新旧脚本混用导致的报错

### Requirement: 过渡期接口兼容

在新前端完全切换之前，服务端 MUST 保留旧页面使用的接口路径与响应形状。旧接口的字段 MUST NOT 被删除或改名；新增字段 MUST 向后兼容。

#### Scenario: 旧页面访问新服务
- **WHEN** 旧 `web/` 页面指向新服务端
- **THEN** 供应商列表、合同到期、合同状态查询均正常返回
- **AND** 旧页面无需修改即可完成一次导出

#### Scenario: 旧接口新增字段
- **WHEN** 为 `contract_expiry` 增加一个统计字段
- **THEN** 旧前端忽略该字段且行为不变
