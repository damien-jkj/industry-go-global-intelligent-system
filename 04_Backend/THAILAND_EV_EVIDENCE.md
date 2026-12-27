# 泰国新能源汽车：税费、准入与充电资料补充

核对日期：2026-11-30。新增 11 条资料、10 项结构化观测。全部标记为 AI 整理、待人工复核，未将机器核对冒充人工审核。旧记录、旧摘要与复核版本保留。

## 新增资料

| 资料 | 能回答的内容 | 时间与适用边界 |
| --- | --- | --- |
| [BOI 2026-11-20 公告](https://www.boi.go.th/upload/content/PR210_2569.pdf) | 无泰国生产基地的进口 BEV／REEV，2027 年起 35% 消费税方向 | 消费税不是关税。公告仍提到完善细节，需联读最终条例和企业适用条件 |
| [税务局第 807 号法令](https://www.rd.go.th/fileadmin/user_upload/kormor/newlaw/dc807.pdf) | 一般增值税减征安排延续至 2027-09-30 | 与[税务局法令目录](https://www.rd.go.th/1603.html)、税率说明交叉核对，不外推至 2027 第四季度 |
| [税务局进口 VAT 指引](https://www.rd.go.th/english/6043.html) | CIF、进口关税、适用消费税及其他税费如何计入 VAT 税基 | 页面是一般指引，不提供具体车辆的全部税率 |
| [EV3.5 内阁通过原方案](https://www.boi.go.th/upload/content/PR136_2566.pdf) | 第 3—4 年乘用车补贴分档、历史整车进口减免窗口 | 原方案是历史政策文本。2024—2025 进口减免不自动延长至 2027 |
| [BOI 出口折算政策与市场统计](https://www.boi.go.th/index.php?language=en&page=press_releases_detail&topic_id=137207) | 出口履约折算 1.5、2025 上半年 BEV 乘用车注册与 2025-03 充电数据 | 履约系数不是产量或增长率。半年与全年注册量不混用 |
| [BOI 2026 指南：本地零部件激励](https://www.boi.go.th/upload/content/BOI_A_Guide_EN.pdf?v=20261125090905#page=58) | BEV 的 MiT 40% 原料价值条件及申请／证明截止期 | 特定额外投资激励条件，不是所有进口车辆或 ACFTA 的统一比例 |
| [BOI 2026 指南：整车项目标准](https://www.boi.go.th/upload/content/BOI_A_Guide_EN.pdf?v=20261125090905#page=106) | UN R100、ABS／ESC、UN R94／R95 及主管机关要求 | 投资项目条件，不替代完整进口型式认证清单 |
| [TISI 许可检验目录](https://appdb.tisi.go.th/tis_devs/p12/pr.php) | 第 470 项 TIS 3026-2563 的许可检验资料入口 | 已核对目录，扫描文件全文待译审，不臆测强制生效日 |
| [EVAT 2026-07 充电统计](https://evat.or.th/wp-content/uploads/2026/10/EVAT07_Charging-Station-2026_July.pdf) | 4,922 处站点、14,936 个接口及接口类型 | 排除只服务特定车主的站点。站点、接口、功率和利用率分别判断 |
| [EVAT 2026-09 现状海报](https://evat.or.th/wp-content/uploads/2026/10/Poster09_Current-Status_2026_Sep.pdf) | 截至 2026-09-30 公共充电站约 5,021 处 | 保留“约”，全国数量不能替代具体城市可达性分析 |
| [泰国海关 ACFTA 目录](https://www.customs.go.th/cont_strc_simple_net_with_download.php?ini_content=usage_fta_and_wto_01_03&ini_menu=menu_interest_and_law_160421_01&left_menu=menu_fta_and_wto) | Form E、原产地资格及优惠申请规则入口 | 中国发货不自动等于中国原产或零关税，具体 HS 与优惠税率仍需查询 |

两条 BOI 指南记录是同一本指南的不同章节，分别记录激励和车辆安全条件，保留 parentDocument 与 sourceSection 关联，不按两份独立报告计数。

## 为什么以前只看到“待核查建议”

现有问答按关键词评分选取前 5 条。综合问题同时出现市场、消费者、政策等词时，消费者研究得分较高，大量论文可能挤掉非论文的政策及统计资料。论文不能证明现行税法，因此模型只能提示核查。

此次保持目标资料最多 5 条、跨国参考最多 4 条，按问题实际涉及的政策、市场观测、充电设施、本地制造和消费者研究维度保留候选。单一研究问题不强插法规，纯法规问题仍排除论文。新增充电、本地制造、政策等检索词。

## 加入正在运行的 MySQL

种子数据加入后，已有数据库不会自动覆盖更新。重启后端，登录管理员或分析员，在“资料审核”点击“同步新增资料到数据库”。对应接口为 `POST /api/sources/import-seed`。

导入按 ID 增量处理，重复执行会跳过已有记录，保留原人工修订和版本。若只需命令行，在已配置 MySQL 环境变量的后端终端执行：

```powershell
cd D:\软工管\04_Backend
.\.venv\Scripts\python.exe scripts\import_seed.py
```

不要为了清除“待核查”而改写真实性标签。车型、HS、原产地、企业资格和最终实施细则缺失时，仍应显示具体待核查项。

## 建议验证问题

> 一家中国新能源汽车企业计划于 2027 年进入泰国，采用整车出口还是本地组装？请分别说明现有官方资料已能确认的消费税政策方向、增值税有效期、补贴条件和本地化激励，并结合最新充电设施统计分析。区分消费税与进口关税，逐项引用来源；对尚缺最终细则、车型和原产地资格的部分单列核查项。

合格输出应同时引用官方税费和充电统计，保留现行／未来／历史窗口边界。是否真正改善回答质量，仍需在导入且重启后做真实模型请求验证。
