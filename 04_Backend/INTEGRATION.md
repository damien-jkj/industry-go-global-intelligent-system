当前数据库已切换 MySQL，启动前请先按 [MYSQL.md](MYSQL.md) 配置。本文 SQLite 配置为历史记录。

# 第二阶段：数据库、账号权限、模型适配

## 中期演示启动

在后端终端：

```powershell
cd D:\软工管\04_Backend
$env:APP_DEMO_ACCOUNTS = '1'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

明确启用演示账号后初始化 enterprise、analyst、admin，统一演示密码 Demo123!。
密码采用带随机 salt 的 scrypt 哈希；会话随机生成，数据库只保存 token 哈希，有效期一小时，退出立即撤销。
账号仅用于本机中期展示。暂未实现登录限速、密码重置、生产账号管理与 HTTPS，不用于公网部署。

数据库默认 data/application.sqlite3，已忽略提交。APP_DB_PATH 可指定独立测试数据库。
SQLite 为中期单机持久化方案，不声称已经使用 MySQL；后续迁移需团队确认。
首次从 sources.json 导入，之后不覆盖数据库编辑。修改来源创建新版本并记录操作人和时间，expected_version 防止并发覆盖。
来源整理方式 curation 与审核状态 reviewStatus 分离，审核不改变 AI 整理的归属。

前端另开终端：

```powershell
cd D:\软工管\05_Frontend
$env:VITE_USE_BACKEND = 'true'
$env:VITE_API_BASE_URL = 'http://127.0.0.1:8000/api'
npm run dev
```

后端模式下登录、来源查询、筛查、问答请求均使用真实 HTTP；默认本地演示模式仍保留。
模型问答当前以泰国/新能源汽车作为页面上下文；不应对其他产品声称完成准入核验。

## 审核与版本（Swagger 可操作）

POST /api/auth/login 获取 token，在 Swagger 的各接口 Header authorization 中填 Bearer token。
PUT /api/sources/{id}：expected_version、summary、reviewStatus（待人工复核/已人工复核）。
GET /api/sources/{id}/versions：保留各版快照和操作人。
只有分析员和管理员能修改与读取版本；企业用户修改返回403。筛查和问答要求登录。
前端“资料审核”已接通真实接口，管理员和分析员可读取资料、核对原文、修订摘要并保存复核状态及历史版本。

## DeepSeek：显式配置后才调用

这是托管 API 适配，不是本机部署开源权重。调用可能计费。
官方文档：https://api-docs.deepseek.com/

在后端启动终端配置：

```powershell
$env:LLM_ENABLED = '1'
$env:LLM_BASE_URL = 'https://api.deepseek.com'
$env:LLM_MODEL = 'deepseek-flash'
# DEEPSEEK_API_KEY 在本机安全设置，不写入前端、Git 或报告截图
```

需由团队真实复核资料，再通过审核接口标为已人工复核。系统只选同国家行业的已复核资料进入提示词；无证据不调用模型；未配置返回503。不会自动将现有 AI 摘要标成已人工复核。
输出限定 answer 与 source_ids，校验引用编号属于本次上下文；这不等于完成逐句事实蕴含验证，模型结论仍需人工评测。当前为结构化范围过滤增强问答，还没有向量检索和相关度排序，不能称为完整 RAG 验收。
本次测试使用 mock 模型响应，没有真实模型调用或计费。
