当前规则补充：完全无检索资料也会调用模型，输出 general_analysis 通用分析，evidence 为空，与有依据回答及跨国参考分开显示；仍需配置密钥和启用开关。

当前规则更新：未人工复核的资料也可用于模型回答；同等主题相关性下优先已复核。响应保留审核状态并列出 unreviewed_source_ids。下文涉及只允许已复核的描述为历史规则，已被本条取代。

# 资料与问答增量（2026-11-29）

资料包扩到30条，新增18条政府门户/贸易指南主题。共包含市场数据、政策公告、业务指引，不等于30部法规。美国商务部的指南是政府机构编写的业务参考与政策转述，不能当作泰国/印尼/越南主管机关原文。所有新增记录仍为AI整理、待人工复核，不自动取得已审核状态。

## 入库

在有 MySQL 环境变量的后端终端暂停服务后执行：

```powershell
.\.venv\Scripts\python.exe scripts/import_seed.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

已存在12条时新增18条；已有3条时新增27条。已存在编号不覆盖，所以旧摘要与审核状态保持。重复执行不重复入库。

## 问答方式

1. 只选已人工复核的资料，按国家、行业与问题主题做规则检索；不是向量检索。
2. 本国资料与其他国家资料分别组成上下文。其他国家只按同行业/同主题选取，不声称已完成经济、制度或市场相似度建模。
3. 真实模型返回 direct_answers（本国有依据的部分）、analogies（其他国家的参考建议）与 gaps（不能确认的部分）。本国证据不足时，本国回答必须为空。
4. 每项回答引用必须属于对应分区。外国资料不能支持目标国法规、税率、资格或确定性合规判断。
5. 程序校验引用编号和国家分区，不代表已经验证每句回答的语义蕴含、所有政策时效或法律适用性。
6. 资料不足时可只给比较建议；两个分区均无相关已审核资料时，不调用模型，明确说明缺失。

后端 GET /api/model/status 返回启用状态、密钥是否配置及模型名，不返回密钥。仅配置完成不代表真实模型请求成功。当前代码增加测试时使用模拟模型，没有调用付费 API。

## 启用真实 DeepSeek

在启动后端的同一个终端设置：

```powershell
$env:LLM_ENABLED = '1'
$env:LLM_BASE_URL = 'https://api.deepseek.com'
$env:LLM_MODEL = 'deepseek-flash'
$keyInput = Read-Host 'DeepSeek API Key' -AsSecureString
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new('', $keyInput).Password
```

不要把密钥写进前端、截图、聊天或 Git。重启后端，前端使用 VITE_USE_BACKEND=true。先由团队核对资料，再通过真实审核 API 标为已人工复核。未审核资料不能用于生成正式回答。前端问答页可查看模型配置状态、选择国家行业，展示三段答案及本次引用版本。

## 问答故障定位与等待预算

问答请求的输入只保留来源、摘要、样本、研究期间、适用范围及相关原始摘要，不传入 AI 评分细节；模型输入截取不代表取得完整原文，返回引用仍按目标国／参考来源分区校验。首轮模型输出上限 8192 token；DeepSeek 问答显式关闭思考模式，若输出截断且剩余总预算至少 20 秒，只自动重试一次（上限 12288 token、要求完整精简 JSON）；不拼接被截断的内容，两轮共用后端总等待预算 120 秒，前端等待上限 135 秒。超时后不会展示晚返回的答案，已经发出的模型调用可能计费。

前端区分 MODEL_TIMEOUT、MODEL_CONNECTION_FAILED、MODEL_AUTH_FAILED、MODEL_RATE_LIMITED、MODEL_CONFIG_INVALID、MODEL_UPSTREAM_ERROR、MODEL_OUTPUT_TRUNCATED、MODEL_RESPONSE_INVALID 和 MODEL_EVIDENCE_INVALID。后端以相同 request_id 记录错误码和异常类型，不记录密钥、问题、模型原始响应或完整上游错误正文。Windows ConnectionResetError / WinError 10054 回调本身不能证明问答生成失败的根因，应结合接口状态码和错误编号定位。


问答截断配置依据：https://api-docs.deepseek.com/guides/thinking_mode/ 与 https://api-docs.deepseek.com/guides/json_mode/ 。关闭思考模式仅作用于资料问答，不改变论文评分算法。自动重试可能增加一次模型调用费用；两轮都必须通过原有引用分区校验。

## AI 生成的温馨提示

智能问答中的温馨提示由同一次问答模型请求返回 `tips` 生成，随国家、问题与检索依据变化，不另发起一次模型调用。每条包含 category、kind、text 和 source_ids；最多 6 条，每条正文最多 400 字符。类别为关税税费、认证标准、法规准入、贸易壁垒或资料与时效，按相关性生成，不强制填满。

kind=evidence 必须引用本次目标市场来源，返回来源日期和复核状态；kind=checklist 为待核查建议，source_ids 必须为空，不能当作已确认的税率、认证义务或贸易壁垒。无检索依据时只允许 checklist。编号与分区校验不等于逐句事实核验。未生成、加载中和本地演示均明确展示相应状态，不用固定提示伪装成智能结果。

验证：原 108 项回归及新增 9 项提示校验测试通过，前端生产构建通过；隔离浏览器验证提示随问题更新、引用与日期状态、手机布局。使用模拟模型，未实际调用付费 API。
