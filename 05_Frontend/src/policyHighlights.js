// Short readings of the original catalogue only. Revised sources use their own text.
const points = {
  'BOI-GUIDE-2026-EV-STANDARDS': '电驱 UN R100 · 制动 UN R13H（ABS / ESC）· 正碰 UN R94 · 侧碰 UN R95',
  'BOI-GUIDE-2026-MIT': '纯电项目需 MiT 证明，本地原料价值占比 ≥ 40%。申请截至 2026 年最后一个工作日。',
  'BOI-REFRESH-2025': 'EV3.5 本地产车登记期限延至 2028 年 1 月，补贴与生产目标挂钩。',
  'TH-DLT-EV-TYPE-2565': 'M1 电驱系统可按公告采用 UN R100 等技术依据，仍需办理型式批准。',
  'TISI-3026-LICENCE-INDEX': 'TIS 3026-2563 属一般标准，不能替代车型批准。',
  'BOI-EV35-2023': 'EV3.5 整车进口减免仅覆盖 2024—2025 年。',
  'BOI-EXCISE-CBU-20261120': 'BOI 新闻稿提及 2027 年起按在泰有无生产基地区分，具体税率以正式文件为准。',
  'CUSTOMS-ACFTA-FORME': '中国—东盟协定可查 Form E，享惠还取决于税号、原产规则和运输条件。',
  'RD-IMPORT-VAT-BASE': '税基含到岸价（CIF）、进口关税、适用的消费税及其他税费。',
  'RD-VAT-807-2026': '2026 年 10 月至 2027 年 9 月，增值税率 6.3%（不含地方税）。',
  'TH-GUIDE-CUSTOMS': '电子报关需随附单据，受限商品另查许可证。',
  'ID-EV-PMK10-2024': '指定电动车项目及税目的进口优惠已于 2025 年 12 月 31 日到期。',
  'ID-TRADE-API-2025': '转售先查 API-U 资格。API-P 自用生产物资原则上不得转售。',
  'ID-DJBC-NIB': '企业识别号 NIB 须具备企业登记、进口商识别及海关访问功能。',
  'ID-DJBC-CIF': '符合条件时以成交价为基础，按到岸价（CIF）估价。',
  'ID-DJBC-PIB': '一般内销进口按申报单 PIB 取得海关登记编号时的归类和税率办理。',
  'ID-PM87-BEV': '上路纯电乘用车加测电池、充电等项目。境外试验报告需核实实验室资质。',
  'ID-POLRI-CBU-2021': '首次办理 BPKB 和 STNK 均列有车型登记凭证、SUT、SRUT 和海关进口证明。',
  'ID-PM23-TYPE': '检查车架编号及状况、电机编号与型号。进口上路车辆还需逐车登记。',
  'ID-GUIDE-IMPORT': '常见单证有形式发票、商业发票和装箱单（美国出口商指引）。',
  'ID-GUIDE-CUSTOMS': '特殊配置可能造成海关估价与发票价不同。'
}

export function policyHighlight(doc) {
  const text = doc.key_points || doc.note?.text
  if (!text) return '详见原文'
  return doc.version === 1 && points[doc.source_id] || text
}
