"""Local CJK Markdown report rendering. No external links or assets fetched."""
import io
from threading import Lock
import json
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib.colors import HexColor
from xml.sax.saxutils import escape
from markdown_it import MarkdownIt
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont, TTFError
from pathlib import Path
import os
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer

class FontUnavailable(RuntimeError):
    pass


_font_lock = Lock()


def ensure_font():
    with _font_lock:
        if 'ReportChinese' in pdfmetrics.getRegisteredFontNames():
            return
        for path in (
            os.getenv('REPORT_CJK_FONT'),
            'C:/Windows/Fonts/msyh.ttc',
            'C:/Windows/Fonts/simsun.ttc',
            '/System/Library/Fonts/STHeiti Light.ttc',
            '/System/Library/Fonts/Supplemental/Songti.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
        ):
            try:
                if path and Path(path).is_file():
                    pdfmetrics.registerFont(TTFont('ReportChinese', path))
                    return
            except (OSError, TTFError):
                continue
        raise FontUnavailable('请设置 REPORT_CJK_FONT 指向可用的中文 TrueType 字体，或使用 Word 导出。')


def compile_pdf(title, body):
    ensure_font()
    buf=io.BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=A4,title=title,leftMargin=54,rightMargin=54,topMargin=62,bottomMargin=56)
    blocks=[]
    def paragraph(text,size):
        style=ParagraphStyle('report',fontName='ReportChinese',fontSize=size,leading=size*1.65,spaceAfter=9,spaceBefore=10 if size in (13,16) else 0,keepWithNext=size>11,textColor=HexColor('#103e49' if size>11 else '#293b43'),wordWrap='CJK')
        blocks.append(Paragraph(text,style))
    paragraph(escape(title or '研究报告'),21)
    size=11
    bullet=''
    table_rows=None
    for token in MarkdownIt('commonmark',{'html':False}).enable('table').parse(body):
        if token.type=='table_open':
            table_rows=[]
            continue
        if table_rows is not None:
            if token.type=='tr_open':
                table_rows.append([])
            elif token.type=='inline':
                cell_style=ParagraphStyle('cell',fontName='ReportChinese',fontSize=9,leading=14,wordWrap='CJK',
                    textColor=HexColor('#ffffff' if len(table_rows)==1 else '#233f49'))
                table_rows[-1].append(Paragraph(escape(token.content),cell_style))
            elif token.type=='table_close':
                cols=len(table_rows[0])
                if cols > 10:
                    # Wide tables would be illegible on A4. Keep every cell in reading order.
                    for row in table_rows:
                        paragraph(" ｜ ".join(cell.text for cell in row), 10)
                elif cols:
                    table=Table(table_rows,colWidths=[(doc.width-12)/cols]*cols,repeatRows=1,splitInRow=1)
                    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),HexColor('#185561')),
                        ('ROWBACKGROUNDS',(0,1),(-1,-1),[HexColor('#f1f6f6'),HexColor('#ffffff')]),
                        ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('TOPPADDING',(0,0),(-1,-1),7),
                        ('BOTTOMPADDING',(0,0),(-1,-1),7)]))
                    blocks.extend([table,Spacer(1,10)])
                table_rows=None
            continue
        if token.type=='heading_open':size=16 if token.tag in ('h1','h2') else 13
        elif token.type=='list_item_open':bullet='• '
        elif token.type=='fence' and token.info.strip()=='market-share':
            try:
                spec=json.loads(token.content)
                rows=spec['rows']
                year=int(spec['year'])
                if not 2<=len(rows)<=3 or not all(isinstance(name,str) and 0<=value<=100 for name,value in rows):continue
                graph=Drawing(405,44+24*len(rows))
                def label(x,y,text):
                    graph.add(String(x,y,text,fontName='ReportChinese',fontSize=10))
                label(0,graph.height-13,f'{year} 年 · 中国来源占纯电乘用车进口额的比例')
                for i,(name,value) in enumerate(rows):
                    y=graph.height-38-i*24
                    label(0,y,name[:12])
                    for width,color in [(220,'#eaf1f2'),(2.2*value,'#087d83')]:
                        graph.add(Rect(115,y,width,9,fillColor=HexColor(color),strokeWidth=0,strokeColor=None))
                    label(345,y,f'{value:.2f}%')
                label(0,1,'来源  UN Comtrade · HS 870380')
                blocks.append(graph)
            except (ValueError,KeyError,TypeError):
                continue
        elif token.type in ('fence','code_block'):paragraph(escape(token.content).replace('\n','<br/>'),10)
        elif token.type=='inline':
            parts=[]
            for child in token.children or []:
                if child.type in ('hardbreak','softbreak'):parts.append('<br/>')
                elif child.type=='strong_open':parts.append('<font color="#086575">')
                elif child.type=='strong_close':parts.append('</font>')
                else:parts.append(escape(child.content))
            paragraph(bullet+''.join(parts),size)
            bullet=''
            size=11
    def page_frame(canvas, document):
        width,height=A4
        canvas.saveState()
        canvas.setFont('ReportChinese',9)
        canvas.setFillColor(HexColor('#516970'))
        canvas.drawString(54,height-36,'远航   /   市场研究')
        canvas.setStrokeColor(HexColor('#cadbdd'))
        canvas.line(54,height-44,width-54,height-44)
        canvas.line(54,41,width-54,41)
        canvas.drawRightString(width-54,26,f'第 {document.page} 页')
        canvas.restoreState()
    doc.build(blocks,onFirstPage=page_frame,onLaterPages=page_frame)
    return buf.getvalue()
