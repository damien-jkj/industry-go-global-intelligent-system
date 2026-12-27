import pytest
from scripts.wto_reference import build, CODES

HS = ('id,classification,classification_version,aggregation_level,product_code,description_en\n'
      + ''.join(f'hs22-{code},HS,HS22,6,{code},sample\n' for code in CODES)).encode()
OVERALL = ('reporter_code,data_type,year,coverage\n'
           + ''.join(f'{code},{kind},2025,WTO IDB\n{code},{kind},2026,N/A\n'
                     for code in ('C764','C360') for kind in ('MFN','NON-MFN'))).encode()


def test_classification_coverage_is_not_a_rate():
    doc = build(HS,OVERALL+b'C764,MFN,2027,Multiple\n','2027-01-01')
    assert doc['markets']['泰国']['MFN']=={'year':'2027','source':'Multiple'}
    assert doc['markets']['泰国']['NON-MFN']['year']=='2025'
    assert doc['markets']['印度尼西亚']['MFN']['year']=='2025'
    with pytest.raises(ValueError):
        build(HS.replace(b'HS22',b'HS17'),OVERALL,'2027-01-01')
    with pytest.raises(ValueError):
        build(HS,OVERALL+b'C360,MFN,2025,N/A\n','2027-01-01')
