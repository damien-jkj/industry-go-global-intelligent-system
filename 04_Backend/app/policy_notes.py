"""Source-specific reading notes for screening. Never grant policy admission."""

# v1 is the original project catalogue. Suppress notes after any source revision.
NOTES = {
    'RD-IMPORT-VAT-BASE': (
        'https://www.rd.go.th/english/6043.html', '税务局进口商品说明 §3.2',
        '进口增值税税基包括到岸价（CIF）、进口关税，以及适用的消费税和其他税费。',
        '先把运费、保险和各项税费分列，避免只按车价估算进口增值税。'),
    'RD-VAT-807-2026': (
        'https://www.rd.go.th/fileadmin/user_upload/kormor/newlaw/dc807.pdf',
        '第 807 号王室法令第 1–2 页',
        '本次延长安排自 2026 年 10 月 1 日生效，减征期延续至 2027 年 9 月 30 日。法令列出的增值税率为 6.3%，未包含地方税。',
        '按增值税纳税义务发生日核对。不能将 6.3% 当作进口关税或含地方税的总税率。'),
    'BOI-EXCISE-CBU-20261120': (
        'https://www.boi.go.th/upload/content/PR210_2569.pdf', 'BOI 第 210/2569 号新闻稿第 1 页',
        '新闻稿讨论自 2027 年 1 月起的整车消费税安排，区分企业在泰国有无生产基地。',
        '核实制造商在泰生产情况和正式实施文件，不能用新闻稿确定本车税率。'),
    'ID-EV-PMK10-2024': (
        'https://www.jdih.kemenkeu.go.id/dok/pmk-10-tahun-2024/summary',
        '印尼财政部 PMK 10/2024 摘要',
        '指定电动车项目及税目适用的原进口优惠截至 2025 年 12 月 31 日。',
        '仅用于历史对照。后续批次需查申报时有效的税则及项目资格。'),
    'ID-GUIDE-IMPORT': (
        'https://www.trade.gov/knowledge-product/indonesia-import-requirements-and-documentation',
        '美国商务部 ITA 进口单证指引 · 2025-11-17',
        '指引列出形式发票、商业发票、装箱单等常见材料，面向美国出口商。',
        '可用于准备单证。中国发货前仍需向印尼进口方核实具体商品的许可和单证要求。'),
    'ID-GUIDE-CUSTOMS': (
        'https://www.trade.gov/country-commercial-guides/indonesia-customs-regulations',
        '美国商务部 ITA 海关指引 · 2025-11-17',
        '指引提示实际海关估价可能与发票价格不同，尤其要留意特殊配置造成的价格差异。',
        '保留合同、付款凭证和配置明细，向报关方确认估价依据。该指引不能确定本批完税价格。'),
}


# Keep the fixed explanations tied to the exact source cited by each report.
TH_EV_SOURCES = {
    'TH-DLT-EV-TYPE-2565': 'https://legal.dlt.go.th/repository/attachments/805_662.pdf',
    'TISI-3026-LICENCE-INDEX': 'https://appdb.tisi.go.th/tis_devs/p12/pr.php',
}


ID_CBU_URL = 'https://k3i.korlantas.polri.go.id/api/web/uploads/regulation_doc/PERPOL%20NOMOR%207%20TAHUN%202021%20TENTANG%20REGISTRASI%20DAN%20IDENTIFIKASI%20KENDARAAN%20BERMOTOR.pdf'


def reading_note(row):
    if row['id'] == 'ID-TRADE-API-2025':
        if (row.get('version') != 1 or row.get('snapshotHash')
                or row.get('url') != 'https://peraturan.go.id/files/permendag-no-16-tahun-2025.pdf#page=9'
                or row.get('reviewStatus') != '待人工复核'
                or not all(row.get(k) for k in ('location','summary','scope','impact'))):
            return None
        return dict(locator=row['location'], text=row['summary'] + row['scope'],
                    action=row['impact'], checked_on='2026-12-26',
                    reference_title='法规状态与修订记录',
                    reference_url='https://peraturan.bpk.go.id/Details/323106/permendag-no-16-tahun-2025')

    if row['id'] == 'ID-POLRI-CBU-2021':
        if (row.get('version') != 1 or row.get('snapshotHash') or row.get('url') != ID_CBU_URL
                or row.get('reviewStatus') != '待人工复核' or not row.get('registrationSteps')):
            return None
        return dict(locator=row['location'], text='规定自 2021 年 5 月 5 日起施行。' + row['summary'] + row['scope'],
                    steps=row['registrationSteps'], action=row['impact'], checked_on='2026-12-26',
                    reference_title='第 47 条 · STNK', reference_url=ID_CBU_URL+'#page=41')

    if row['id'] in TH_EV_SOURCES:
        if (row.get('url') != TH_EV_SOURCES[row['id']] or row.get('version') != 1
                or row.get('snapshotHash') or row.get('reviewStatus') != '待人工复核'):
            return None
        if row['id'] == 'TISI-3026-LICENCE-INDEX':
            return dict(locator='TISI 许可检验目录 · TIS 3026-2563',
                        reference_url='https://a.tisi.go.th/t/?n=3026-2563', reference_title='TISI 标准详情',
                        text='TISI 将 3026-2563 列为一般标准，2020 年 5 月 29 日开始使用。标准日期与陆路运输厅型式批准的施行日期不同。',
                        action='按车型核对电驱与储能系统技术文件，不能仅凭目录判定免办或已获批准。',
                        checked_on='2026-12-26')
        if all(row.get(k) for k in ('location','summary','impact','scope')):
            return dict(locator=row['location'], text='2023 年 1 月 1 日起施行。' + row['summary'] + row['scope'],
                        reference_url='https://legal.dlt.go.th/gen2/article/701', reference_title='DLT 法规库',
                        action=row['impact'], checked_on='2026-12-26')
        return None
    if row['id'] in {'ID-DJBC-NIB', 'ID-DJBC-CIF', 'ID-DJBC-PIB', 'ID-PM23-TYPE', 'ID-PM87-BEV'}:
        if (row.get('version') == 1 and not row.get('snapshotHash')
                and row.get('reviewStatus') == '待人工复核'
                and all(row.get(k) for k in ('location','summary','impact'))):
            locator, text = row['location'], row['summary']
            if row['id'] == 'ID-PM87-BEV':
                if row.get('url') != 'https://jdih.dephub.go.id/peraturan/detail?data=7mIJDui1aRy2JjzK4ZLFWw8QkzbVeiGCB8W2gszWrzOx48gtyujSY0v4TpzFlUPh4O8LN7Y0znvoQ4fTvicLk9q88gj3EjXMIPT4OWDHigDuT672YA1JIoDTd7C5fEZGPGcpK0OcrAIy8qGIPtND9ckvx9':
                    return None
                return dict(locator=locator, text=text, action=row['impact'], checked_on='2026-12-26')
            if row['id'] == 'ID-PM23-TYPE' and row.get('url') == 'https://jdih.dephub.go.id/peraturan/detail?data=9keDrWOQGRJ4zK2mVNgOQm4jvowuH74fG4vQi6BxdVHl4Tz2YxCa3xQ4qC4xgKbymz8MR4zAjhsbV4vQgnMKV7Z74vW6Twck78q4eSkwFqJBJZ019ebnSF9rE4lSp3T2xEBv8q0cx7iy2QJ8sykJlBaz3q':
                locator += '、第 65 条第 1 款（第 3、25 页）'
                text += '对拟上路的进口车辆，进口企业负责人还需逐车办理车型登记。'
            return dict(locator=locator, text=text, action=row['impact'], checked_on='2026-12-25')
        return None
    note = NOTES.get(row['id'])
    if (not note or row.get('version') != 1 or row.get('url') != note[0]
            or row.get('snapshotHash') or row.get('reviewStatus') != '待人工复核'):
        return None
    _, locator, text, action = note
    return dict(locator=locator, text=text, action=action, checked_on='2026-12-25')
