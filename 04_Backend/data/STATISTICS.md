# 年度数据来源

- [IEA Global EV Outlook 2026](https://www.iea.org/reports/global-ev-outlook-2026)，CC BY 4.0。经 [OWID 整理](https://catalog.ourworldindata.org/garden/iea/2026-06-18/ev_charging_points/ev_charging_points.parquet) 的充电点原表保存为 ev_charging_points.parquet。iea_ev.csv 取系统支持国家的 public_charging_points，剔除缺值和地区合计，有快慢分项时核对相加结果。2010–2025 年，42 个市场，437 个值。统计口径为公共充电点，不可当作充电站数。
- [UN Comtrade](https://comtradeplus.un.org/) 的 comtrade/*.json 保存 2017–2025 年 HS 870380 进口额，全球伙伴，当年美元，查询参数见 app/extra_feeds.py。快照不是实时数据。
- 缺项补采只请求选定年份尚缺的国家与指标。无来源的市场保持空白，冲突不覆盖。新增记录待人工复核。
