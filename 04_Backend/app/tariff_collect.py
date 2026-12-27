"""Fixed public sources only. Extract observations, never a shipment's effective rate."""
import csv
import hashlib
import io
import os
import re
import time
from urllib.parse import urljoin, urlsplit

import httpx
from pypdf import PdfReader

from .tariff_history import TABLES, VEHICLES

HS = ('87038097', '87038098')
WTO = 'https://api.wto.org/ttd-standard/reference/data-availability/wto-idb'
ECONOMIES = {'C764': '泰国', 'C360': '印度尼西亚'}
LIMIT = 64 * 1024 * 1024


def schedule(country, scheme, page, *mirrors):
    source = TABLES[country][scheme]
    return dict(country=country, scheme=scheme, page=page, title=source['title'],
                urls=[source['url'].split('#')[0], *mirrors])


FEEDS = {
    'th-base': schedule('泰国', 'ordinary', 456),
    'th-acfta': schedule('泰国', 'acfta', 342,
                         'https://old-www.customs.go.th/data_files/70b31bc6bcfb5f69586d724cba929620.pdf'),
    'id-base': schedule('印度尼西亚', 'ordinary', 617,
                        'https://peraturan.bpk.go.id/Home/Download/209374/26_PMK.010_2022.pdf'),
    'id-acfta': schedule('印度尼西亚', 'acfta', 395,
                         'https://api.insw.go.id/assets/upload/intr/1649034282492.pdf'),
    'id-bkpm': dict(country='印度尼西亚', scheme='ordinary', page=13,
                    title='印尼投资部 · 附件 IV 整车最惠国税率对照',
                    urls=[VEHICLES['印度尼西亚']['crosscheck']['url'].split('#')[0],
                          'https://jdih-storage.bkpm.go.id/jdih/jdih/2024PermeninveshilBKPM001-.pdf']),
    'wto-idb': dict(country='两国', scheme='coverage', page=None,
                    title='WTO IDB · 年度税则通知覆盖', urls=[WTO]),
}


def coverage(raw):
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if not {'reporter_code','data_type','year','coverage'} <= set(reader.fieldnames or []):
        raise ValueError('format')
    years = {}
    for row in reader:
        country = ECONOMIES.get(row['reporter_code'])
        if not country or row['data_type'] != 'Tariffs':
            continue
        year, flag = row['year'], row['coverage']
        if not re.fullmatch(r'(19|20)\d{2}', year or '') or flag not in ('Yes','No','N/A'):
            raise ValueError('format')
        values = years.setdefault(country, {})
        if values.setdefault(year, flag) != flag:
            raise ValueError('ambiguous')
    if set(years) != set(ECONOMIES.values()):
        raise ValueError('incomplete')
    return dict(years=years)


def parse_rows(key, text):
    lines = [' '.join(l.split()) for l in text.splitlines() if l.strip()]
    if key=='id-acfta' and 'ACFTA' not in text:
        raise ValueError('layout')
    if key=='id-base' and ('ACFTA' in text or 'Import Duty' not in text):
        raise ValueError('layout')
    if key=='th-base' and 'ลดลงเหลือ' not in text:
        raise ValueError('layout')
    rates, excerpts = {}, {}
    for hs in HS:
        code = '8703.80.' + hs[-2:]
        matches = [n for n,line in enumerate(lines) if re.search(r'(?<![.\d])'+re.escape(code)+r'(?![.\d])',line)]
        if len(matches) != 1:
            raise ValueError('ambiguous')
        i, = matches
        line = lines[i]
        number = r'(\d{1,3}(?:[.,]\d+)?)'
        found = None
        if key == 'th-base' and line.startswith(code+' 00 '):
            found = re.search(r' \d+ - - '+number+r' - -$', line)
        elif key == 'th-acfta' and line.startswith(code+' 00 '):
            if 'ยกเว้นอากร ทุกประเทศ เว้นแต่บรูไน อินโดนีเซีย ลาว' in line and i+1 < len(lines):
                tail = lines[i+1]
                prefix = '' if hs.endswith('97') else 'แต่ไม่รวมรถขนส่งบุคคลชนิดแวน) '
                if tail == prefix + 'มาเลเซีย เมียนมา ฟิลิปปินส์ และเวียดนาม':
                    line += ' '+tail
                    rates[hs] = 0
        elif key == 'id-bkpm' and 'MFN' in text and 'LAMPIRAN IV' in ' '.join(lines):
            if hs.endswith('98'):
                # In Annex IV the two percentages start above the vertically centred code.
                if i < 3 or not lines[i-3].startswith('Mobil lainnya ') or 'CBU' not in line:
                    raise ValueError('layout')
                line = ' '.join(lines[i-3:i+1])
            found = re.search(r' (?:Sedan|lainnya) \d+% '+number+r'%', line)
        elif key in ('id-base','id-acfta') and line.count('%')==1:
            found = re.search(r' '+number+r'\s*%$', line)
        if found:
            rates[hs] = float(found[1].replace(',','.'))
        if hs not in rates or not 0 <= rates[hs] <= 100:
            raise ValueError('layout')
        excerpts[hs] = line[:400]
    return dict(rates=rates, excerpts=excerpts)


def parse(key, raw):
    if not raw or len(raw)>LIMIT:
        raise ValueError('size')
    if key == 'wto-idb':
        doc = coverage(raw)
    else:
        if not raw.startswith(b'%PDF-') or b'%%EOF' not in raw[-2048:]:
            raise ValueError('not_pdf')
        reader = PdfReader(io.BytesIO(raw))
        page = FEEDS[key]['page']
        doc = parse_rows(key,reader.pages[page-1].extract_text(extraction_mode='layout'))
    return dict(doc, digest=hashlib.sha256(raw).hexdigest())


def download(client, url, token=None, redirected=False):
    headers = {'Ocp-Apim-Subscription-Key':token} if token else {}
    if token and url != WTO:
        raise ValueError('destination')
    with client.stream('GET',url,headers=headers,follow_redirects=False) as r:
        if r.is_redirect and not token:
            target = urljoin(url,r.headers.get('location',''))
            dest = urlsplit(target)
            if (dest.scheme == 'https' and dest.hostname == urlsplit(url).hostname
                    and dest.port in (None,443) and not dest.username and target != url
                    and not redirected):
                return download(client,target,redirected=True)
        r.raise_for_status()
        if int(r.headers.get('content-length','0')) > LIMIT:
            raise ValueError('size')
        buf = bytearray()
        started = time.monotonic()
        for block in r.iter_bytes(65536):
            if time.monotonic()-started > 900:
                raise TimeoutError()
            if len(buf)+len(block)>LIMIT:
                raise ValueError('size')
            buf.extend(block)
        return bytes(buf)


def collect(key, client):
    token = os.getenv('WTO_TTD_KEY','').strip() if key == 'wto-idb' else None
    if key == 'wto-idb' and not token:
        return dict(status='no_key',attempts=[])
    attempts = []
    for url in FEEDS[key]['urls']:
        for trial in range(2):
            try:
                raw = download(client,url,token)
                doc = parse(key,raw)
                return dict(status='ok',url=url,attempts=attempts,**doc)
            except httpx.HTTPStatusError as exc:
                code = exc.response.status_code
                reason = 'HTTP '+str(code)
                retry = code in (502,503,504)
            except (httpx.TransportError,TimeoutError):
                reason, retry = 'network', True
            except Exception as exc:
                # Never include response bodies, credentials or remote exception text.
                reason = str(exc) if type(exc) is ValueError and str(exc) in {
                    'ambiguous','size','layout','format','incomplete','not_pdf'} else 'parse_failed'
                retry = False
            attempts.append(dict(url=url,reason=reason))
            if not retry or trial:
                break
            time.sleep(1)
    return dict(status='failed',attempts=attempts)
