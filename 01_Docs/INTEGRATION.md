# 远航系统整合与交接说明

**交接分支** `final_integration`　·　**整合来源** 原分支 `ff9948d`、主线 `b3b4761`、LXY `c6d7144`

远航面向正在评估海外市场的中国新能源汽车企业。即使还没有海外客户或渠道报价，用户也能先比较市场，再判断进入目标市场的条件、值得接洽的渠道和需要核实的问题。

## LXY 从这里开始

已接入 LXY 的多市场品牌与车型、V2 预测、逐题研判和报告编辑功能。保留商品准入、无指定国家的问答、资料分级、采集和审核。首页默认直接筛选市场，生成排名无需模型。

**获取代码**　已有本地仓库的同学先保存手头改动，再在仓库根目录执行以下命令。已有个人开发分支可以继续保留。

```sh
git fetch origin
git switch final_integration
git pull --ff-only origin final_integration
git log -1 --oneline
```

**首次启动推荐 AI 模式**　准备 Python 3.12、Node.js 24 和个人 DeepSeek API Key。在仓库根目录执行下方命令。首次安装需要联网，演示使用临时 SQLite，无需安装 MySQL。

启动器优先读取当前终端的 `DEEPSEEK_API_KEY`，未设置时会提示输入，输入内容不显示。调用按该密钥所属账户计费。只体验本地计算时，去掉最后一行的 `--ai` 即可。

Windows PowerShell

```powershell
cd 04_Backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe scripts/team_demo.py --build --ai
```

macOS / Linux

```sh
cd 04_Backend
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock.txt
.venv/bin/python scripts/team_demo.py --build --ai
```

打开 [本机演示页](http://127.0.0.1:8174/)，使用企业演示账号 `enterprise` 和密码 `Demo123!`。进入“AI 研究助手 → 设置”，在“自动识别问题”下确认回答方式为“智能分析 · DeepSeek”。推荐市场时，确认计费后可在回答末尾核对模型名称。地图查询、品牌统计和基础排名可由本地计算完成。

再次运行时保留 `--ai`，前端没有更新可省略 `--build`。停止前导出需要保存的报告，临时库会随进程退出而清空。

### 快速验收

| 入口 | 操作 | 预期结果 |
| --- | --- | --- |
| 首页 → 商品准入 | 泰国、全新纯电乘用整车、一般贸易出口，保留标准模式 | 先看到渠道建议和车型批准条件。展开 HS 870380 可查看纯电与插混的区别，已有询盘时可复制核价清单 |
| 商品准入 | 切换到印尼，再切换为当地生产投资 | 印尼整车进口先看转售资格。改为投资后切换到生产项目条件，整车进口测算消失 |
| AI 研究助手 | 不选国家，问“近两年电动乘用车销量趋势如何？” | 展示有可比数据的市场及年度销量、同比和来源。可继续指定国家提问 |
| 全球市场洞察 → 全球品牌与车型 | 选择新加坡，再问助手“新加坡 2026 年比亚迪和特斯拉的品牌份额如何？” | 核对同一期间的注册量及品牌份额，留意当前快照只到 11 月 |
| 首页 → 市场机会评估 | 筛选欧洲市场，展开 2025 年评估的“市场预测” | 分别查看进口增量、增速和中国来源进口增量。预测不改变排名 |
| 市场机会评估 → 我的研究报告 | 生成研究报告，保存新版本，导出 Word 或预览并下载 PDF | 版本可回查，研究范围和预测随报告保留 |

**更新依赖**　旧环境也要重新安装 `04_Backend/requirements.lock.txt` 并重启后端。PDF 使用服务器本机中文字体，自动查找 Windows 微软雅黑或宋体、macOS 华文黑体或宋体、Linux 文泉驿正黑。找不到字体时将 `REPORT_CJK_FONT` 设置为可读的中文 TrueType 字体路径，重启后端。仍可用 Word 导出。

**可选 AI 撰写**　从评估结果生成报告，点“AI 撰写”，输入关注点并提交，预览后可采用或撤销。此功能使用通用 DeepSeek 配置，仅设置问答密钥时不可用。基础报告、PDF 和本地 V2 快照无需付费模型。

### 品牌数据如何接入

- 品牌与车型展示优先看 `05_Frontend/src/RegistrationMarket.vue`，数据口径和问答分别看 `registrations.js`、`registrationAnswer.js`，离线脚本在 `04_Backend/scripts/`。英马基础数据使用 `registration_market.py`，多市场、最新补充和欧洲历史档案分别使用 `brand_coverage.py`、`recent_brands.py`、`registration_history.py`。
- 新增数据时保留市场、期间、动力类型、单位和原始来源。品牌注册量、全国销量、进口金额分开呈现。中国来源进口占比不能直接解释为中国品牌份额。
- 联调时建议用同一市场、品牌和年份，对照页面与 AI 问答的数字。切换市场后再检查一次，缺失数据应明确提示，避免沿用上一市场的结果。
- 当前待补的是两国具体税号在申报日适用的税率。获取可核实的海关资料前，继续保留历史测算标签。下方的审核、调度和采集功能也需按部署环境配置。

## 数据链路与整合范围

论文评分与人工复核沿用团队已有机制，本轮主要补充检索更新、资料使用规则和评测入口。

| 功能 | 整合状态 | 实际能力 | 使用条件与限制 |
| --- | --- | --- | --- |
| 数据采集 | 已整合 | 扫描已配置的官方栏目，检索学术资料，同步市场统计，读取泰国、印尼税表并检查 WTO 通知覆盖 | 可访问的来源、授权和本地快照决定覆盖范围。WTO 覆盖记录不能直接确定商品适用税率 |
| AI 审核 | 已整合，沿用原有评分流程 | 对可用的学术摘要评分，按规则自动通过或转人工复核，记录审核结果 | 需要配置模型。无摘要或模型失败时保留人工处理路径。论文通过审核不能证明某项政策有效 |
| 定时更新 | 已整合，需启用 | 按计划检查已有原文、发现官网新增链接、重新检索最新论文。原文变更进入候选，发布前保留旧版本 | 管理员保存计划后还要运行独立调度进程。关税定时同步单独开启 |
| 失败重试 | 已整合，限关税采集 | 网络异常、超时和 HTTP 502、503、504 时，同一地址最多重试一次。有备用地址时可继续尝试并记录失败原因 | 无备用地址的来源不能切换。授权缺失、格式变化或表格解析失败需检查配置或原件 |
| 数据质量控制 | 已整合 | 候选去重、统计值冲突检查、分级使用、原文和版本追溯 | 同一市场、年份和指标的可比数值存在冲突时保留差异，交由复核。销量、注册量、进口额分开使用 |

## 企业用户如何使用

### 商品准入

从首页点“核查商品准入”，或在侧栏选择“商品准入”。选择目标市场、商品和业务方式后自动筛查。一般贸易出口可补充预计进口月份和产地文件情况。当地生产投资改看项目申请、生产工序和上市条件。

标准模式先回答建议接洽哪类渠道、哪些条件会改变判断。企业尚未接触经销商时，可直接阅读初筛结果和政策依据。已有询盘时再展开核价、材料清单或历史测算。对照技术要求勾选已备材料，进度仅供本次自查，切换条件或离开页面后重置。勾选完成不代表获得准入资格。

有询盘后，展开“已有询盘，核对进口税率与报价”，查看候选税号及车型范围。点击“复制核价清单”，将含市场、月份、原产文件状态的问题交给进口方或报关行。核对答复时查阅目标国海关入口。材料表逐项列明需要准备的文件及获取对象。

展开 HS 870380 可对照纯电与插混的商品范围，并查看 WTO 最惠国及非最惠国数据的最近覆盖年份。商品目录和覆盖表随仓库提供，本机同步过 WTO IDB 时另列年度通知记录。年份只能说明数据覆盖，不能用来认定具体商品的当期税率。更新方法见[关税采集说明](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/TARIFF_PIPELINE.md)。

展开“按 2022 年历史税表试算单车关税”，输入每辆车的计税价格，或点“试算”使用示例金额。两种情景均按计税价格乘以对应历史税率计算，仅比较进口关税。切换为电池、散件或当地生产投资后不再套用整车进口税表。测算与勾选情况不写入报告。

表格按事项列出关键条件及原文链接，表末统一提示需要核对的内容。原始版本使用简明要点，资料修订后显示对应版本的摘要。待复核内容单独标记，原审核状态保持不变，也不会作为标准模式的报告依据。

| 操作 | 页面应显示什么 | 能帮助用户做什么 |
| --- | --- | --- |
| 泰国 → 全新纯电乘用整车 → 当地生产投资 | 整车项目技术要求、本地零部件激励、生产与登记安排 | 研发团队检查检测文件，采购团队整理零部件来源和金额 |
| 切换为一般贸易出口 | 进口税费、原产证明和车型办理资料。符合条件时可展开历史税表 | 报价前核对税目、原产资格和申报时点。历史表值只用于对照 |
| 填入预计进口月份 | 按已收录的时间窗口筛选，区分适用期与历史资料 | 排除已经结束的优惠，避免把整项计划期限当成某一项减免期限 |

### AI 研究助手与报告

- 新对话默认不限市场。问“近两年电动乘用车销量趋势如何？”时，系统按最新可比年度销量展示库内最多五个市场，附年度值、同比和来源。这是销量排序，不能直接当作投资优先级。
- 问“泰国和印尼的市场规模相差多少？”可直接在问题中指定市场。涉及认证、税费等问题而缺少目的地时，助手提示需补充的条件。回答方式与资料范围可在“设置”中调整。
- 可用“泰国电动乘用车市场 2024 至 2025 年的销量和新车销售占比如何变化？”核对两项指标。当前快照中销量从 80,400 辆增至 138,000 辆，占比从 13% 升至 23%，两者均包含纯电和插混。
- “让 AI 解读排名”需要通用模型配置。已有本地排名后，若解读超时、被截断或未通过校验，页面显示本次筛选的本地排名和提示。点击“重新生成”并确认后才会再次请求解读，可能计费。数据版本已变化时须重新评估。
- 可从市场机会评估、商品准入或有依据的问答进入报告。保存后在“我的研究报告”查看历史版本。引用前应核对统计口径、资料日期和原文，尤其要区分登记量与销量。
- 严格模式仅使用人工复核资料。标准模式还可使用通过规则核验的统计值、符合条件的快照和 AI 审核通过的学术摘要。探索模式可进一步查看待核验资料。

## 管理员如何维护

1. 在“数据采集任务”中按需打开“官方资讯”“论文资料”“原文更新”或“关税数据”。先检查来源和上次任务状态，再手动执行或配置支持的更新计划。
2. 首次读取原文建立基线。后续变更先检查候选内容，结合“数据质量与审核”核对原文、摘要和记录版本。区分采集数量、去重后候选数量和正式入库数量。
3. 需要定时执行时，在 `04_Backend` 目录使用与 API 相同的数据库和模型环境，只启动一个调度进程。运行 `python scripts/run_updates.py --once` 仅处理本轮到期任务，运行 `python scripts/run_updates.py --poll-seconds 60` 持续轮询。60 秒为检查间隔，各来源按自己的计划执行。
4. 关税定时同步需配置 `TARIFF_SYNC=1`，WTO 来源需配置 `WTO_TTD_KEY`。模型调用可能计费。组员各自在本机配置凭据，仓库中不保存密钥。

## 代码与验收入口

本次整合通过 419 项后端测试、19 项前端测试和 32 项浏览器流程检查，前端构建通过。另在本机核对 54 个品牌数据选项的切换、数字车型名展示以及模拟 AI 简报的采纳和撤销。自动化测试使用模拟响应或关闭模型。另在隔离库通过 DeepSeek 实测泰国销量与新车占比、欧洲市场逐题研判和简报生成。实测仅覆盖这些示例。浏览器脚本使用隔离测试库，避免对团队共享数据库运行写入测试。

以下链接指向 GitHub 整合分支，推送后可用有仓库权限的账号打开。

| 需要核对的内容 | 对应实现 |
| --- | --- |
| 筛查、政策要点及历史税表 | [筛查规则](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/screening.py)、[政策笔记](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/policy_notes.py)、[接口](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/main.py)、[准入页面](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/05_Frontend/src/ProductScreen.vue)、[情景测算与材料清单](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/05_Frontend/src/AccessPlan.vue) |
| 问答与资料范围 | [问答工具](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/qa_tools.py)、[资料准入](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/admission.py)、[研究助手](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/05_Frontend/src/EvidenceQA.vue) |
| 采集、审核和更新 | [官网发现](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/discovery_service.py)、[论文审核](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/academic_review.py)、[统计冲突检查](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/statistics_agent.py)、[调度](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/scripts/run_updates.py)、[关税重试](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/app/tariff_collect.py) |
| 复现与回归 | [环境配置](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/README.md)、[商品筛查测试](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/tests/test_product_screening.py)、[跨市场问答测试](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/04_Backend/tests/test_qa_optional_market.py)、[浏览器流程](https://github.com/damien-jkj/industry-go-global-intelligent-system/blob/final_integration/05_Frontend/tests/integration.cjs) |
