from io import BytesIO

import pytest
from pypdf import PdfReader
from test_academic import client
from app import report_pdf

path = '/api/decision/notebooks/pdf'


def test_pdf_export_chinese_and_table():
    try:
        report_pdf.ensure_font()
    except report_pdf.FontUnavailable:
        pytest.skip('REPORT_CJK_FONT is not configured')
    c = client('enterprise')
    body = '## 市场概览\n\n|市场|进口额|\n|---|---|\n|泰国|123|\n\n**资料** <原文> & 来源'
    response = c.post(path, json={'title': '研究报告', 'body': body})
    assert response.headers['content-type'] == 'application/pdf'
    assert response.headers['cache-control'] == 'no-store'
    text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
    assert all(word in text for word in ['研究报告', '市场概览', '泰国', '123', '<原文>'])


def test_pdf_font_error(monkeypatch):
    def missing():
        raise report_pdf.FontUnavailable('REPORT_CJK_FONT')
    monkeypatch.setattr(report_pdf, 'ensure_font', missing)
    response = client('enterprise').post(path, json={'title': '报告', 'body': '内容'})
    assert response.status_code == 503
    assert 'REPORT_CJK_FONT' in response.json()['detail']
