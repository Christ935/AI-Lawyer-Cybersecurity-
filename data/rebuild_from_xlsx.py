"""Convert the user's two Excel workbooks into LexLeb JSON without third-party packages.

The project bundles the already converted JSON; run this only after replacing raw XLSX.
Usage: python data/rebuild_from_xlsx.py [--validate-only]
"""
from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = Path(__file__).resolve().parent
NS = {'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
      'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}


def column_index(cell_ref: str) -> int:
    letters=re.match(r'[A-Z]+',cell_ref).group(0)
    index=0
    for ch in letters:index=index*26+ord(ch)-ord('A')+1
    return index-1


def load_sheet(path: Path) -> list[tuple[int,list[str]]]:
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        shared=[]
        if 'xl/sharedStrings.xml' in names:
            root=ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in root.findall('s:si',NS):
                shared.append(''.join(x.text or '' for x in si.findall('.//s:t', NS)))
        root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
        results=[]
        for row in root.findall('.//s:sheetData/s:row',NS):
            cells={}
            for cell in row.findall('s:c',NS):
                address=cell.get('r','A1')
                idx=column_index(address)
                typ=cell.get('t')
                if typ=='inlineStr':
                    val=''.join(t.text or '' for t in cell.findall('.//s:t',NS))
                else:
                    value=cell.find('s:v',NS)
                    val=value.text if value is not None else ''
                    if typ=='s' and val: val=shared[int(val)]
                cells[idx]=val or ''
            width=max(cells,default=-1)+1
            results.append((int(row.get('r',len(results)+1)), [cells.get(i,'') for i in range(width)]))
        return results


def convert(kind: str, workbook: str, headers: list[str], validate_only: bool):
    rows=load_sheet(BASE/'raw'/workbook)
    if not rows or rows[0][1][:len(headers)]!=headers:
        raise RuntimeError(f'{workbook}: invalid header row; expected {headers}')
    output=[]
    for excel_row, values in rows[1:]:
        if not any(str(value).strip() for value in values[:len(headers)]):continue
        rec={key:str(values[i]).strip() if i<len(values) else '' for i,key in enumerate(headers)}
        rec['id']=f'{kind}-{excel_row-1:04d}'
        rec['excel_row']=excel_row
        output.append(rec)
    print(f'{kind}: {len(output)} records from {workbook}')
    if not validate_only:
        (BASE/f'{kind}.json').write_text(json.dumps(output,ensure_ascii=False,indent=None),encoding='utf-8')
    return output


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--validate-only',action='store_true');args=p.parse_args()
    convert('ahkam','final_ahkam_dataset.xlsx',
            ['page','ruling_number','ruling_year','ruling_date','court_name','clean_keywords','clean_text'],args.validate_only)
    convert('mawad','mawad_full_dataset.xlsx',
            ['law_name','article_number','start_date','full_text','article_url'],args.validate_only)
