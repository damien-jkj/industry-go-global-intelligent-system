# 远航｜终期证据索引

[D4 两国报告证据与验收](两国报告证据.md) · [真实模型验收及两版报告对照](模型验收.md)

第 1 组 · 2026-12-26 · v1.2 · [最新复验与演示路线](演示与复验.md) · 代码基线 `1492ec6`（[300 项通过](复验结果-1492ec6.csv)）

以下为前次基线 `3449c17` 的需求映射和 243 项执行记录。

沿用[中期设计 §1.2](../SYSTEM_DESIGN_REPORT.md)的需求编号。先查下表的验收条件，再按测试文件名查[逐例执行结果](测试结果.csv)。[验收记录](验收记录.md)另列浏览器与调度实测。提交号可在包含本分支的仓库用 `git show --stat 提交号` 核对。

## 需求、实现与验证

| 编号与用户任务 | 输入与验收条件 | 实现入口 | 自动测试与补充证据 | 版本 |
|---|---|---|---|---|
| R1 登录与权限 | 企业账号不能访问管理接口，注销后旧凭据失效，其他账号不能读取历史报告 | [认证与存储](../../04_Backend/app/store.py) | [身份](../../04_Backend/tests/test_auth_versions.py) · TC03 | e198227 |
| R2 浏览市场资料 | 翻页后指标仍能追溯来源，零售价按市场显示 | [市场](../../04_Backend/app/markets.py) · [车型](../../04_Backend/app/retail.py) | [分页](../../04_Backend/tests/test_market_data.py) · [价格](../../04_Backend/tests/test_retail.py) | 126c33f |
| R3 持续采集 | 计划到期执行，单源失败不拖停其他任务，相同内容不重复入库 | [更新](../../04_Backend/app/refresh_service.py) | [轮询](../../04_Backend/tests/test_scheduler_cycle.py) · TC04 | 3449c17 |
| R4 审核与准入 | 切换证据范围后重新筛选，严格模式缺数时保留空值 | [准入](../../04_Backend/app/admission.py) · [审核](../../04_Backend/app/academic_review.py) | [分级](../../04_Backend/tests/test_admission.py) · TC03 | 3bff8d9、9e913e8 |
| R5 证据问答 | 多轮追问重新检索，旧答引用不得作为本轮新依据 | [问答](../../04_Backend/app/qa_service.py) | [追问](../../04_Backend/tests/test_qa_conversation.py) · 语义质量待评估 | e210b96、3bff8d9 |
| R6 决策扫描 | 检查市场、年份和指标口径，缺数据时不得虚构供需缺口 | [扫描](../../04_Backend/app/decision_service.py) | [决策](../../04_Backend/tests/test_decision.py) · TC01 | 9e913e8 |
| R7 商品筛查 | 按商品、业务方式和月份返回匹配及排除依据，跨期重算 | [筛查](../../04_Backend/app/screening.py) | [筛查](../../04_Backend/tests/test_product_screening.py) · TC01–02 | d6052d5、14909c1、addf37e、2db4041 |
| R7 更新报告 | 补充报价后生成新版，旧版内容不变，换国无旧市场信息 | [报告](../../04_Backend/app/reports.py) | [版本](../../04_Backend/tests/test_live_reports.py) · TC02–03 | defe990、e198227 |
| R8 可视化驾驶舱 | 独立集中展示市场、产业链与充电覆盖 | [规划范围](../SYSTEM_DESIGN_REPORT.md) | 未交付，已有趋势图不能替代整体验收 | 未验收 |

## 课程材料去向

| 材料 | 当前可复用证据 | 还需核对或补交 |
|---|---|---|
| 项目计划书 | [中期范围](../SYSTEM_DESIGN_REPORT.md)可供对照 | 找回开题提交原件，按原目标逐项核对实际交付 |
| 软件需求规格书 | 上表、[报告字段](../report-design/report-data-map.md) | 补非功能指标与测量条件、变更记录、编号对应表，形成正式稿 |
| 系统设计报告 | [中期原版](../系统设计报告.pdf) · [变更说明](设计变更说明.md) | 确认最终版本、署名及导出件 |
| 系统测试报告 | [执行与复测](验收记录.md) · [用例结果](测试结果.csv) | 补实际执行与复核人员、最终构建环境、未测项及结论 |
| 过程总结与会议纪要 | [变更与风险](设计变更说明.md) · [纪要收集要求](../../02_Meeting_Minutes/README.md) | 收齐至少三轮真实记录，对照原计划说明偏差与协作 |
| 演示与运行 | [后端复现](../../04_Backend/REPRODUCE.md) · [前端运行](../../05_Frontend/README.md) | 最终提交版本独立复跑，配套视频、展示 PPT 与 PDF |
| 个人报告与贡献 | 按提交号、评审和交接记录回查 | 每人确认实际负责内容，组长汇总评价，成员核对 |

本索引只登记可定位的证据。正式报告、课程平台提交状态和组员确认需分别核实。
