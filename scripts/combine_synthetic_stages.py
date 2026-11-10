"""Stream synthetic per-run CSVs into one CSV per V6 stage."""
from __future__ import annotations
import argparse, csv, re
from pathlib import Path

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',default='data/synthetic_v6')
    ap.add_argument('--output',default='data/synthetic_v6_combined')
    args=ap.parse_args()
    src=Path(args.input); dst=Path(args.output); dst.mkdir(parents=True,exist_ok=True)
    files=sorted(src.glob('syn-s*-c*-r*.csv'))
    if not files: raise SystemExit(f'No synthetic run CSVs found in {src}')
    handles={}; writers={}; counts={}
    try:
        for path in files:
            m=re.match(r'syn-s([123])-c',path.name)
            if not m: continue
            stage=int(m.group(1)); out=dst/f'synthetic_v6_stage{stage}_combined.csv'
            if stage not in writers:
                h=out.open('w',newline='',encoding='utf-8'); handles[stage]=h
                reader=path.open('r',newline='',encoding='utf-8'); first=csv.reader(reader); header=next(first)
                reader.close(); writers[stage]=csv.DictWriter(h,fieldnames=header); writers[stage].writeheader(); counts[stage]=0
            with path.open('r',newline='',encoding='utf-8') as f:
                r=csv.DictReader(f)
                for row in r: writers[stage].writerow(row); counts[stage]+=1
    finally:
        for h in handles.values(): h.close()
    for stage in sorted(counts): print(f'Stage {stage}: {counts[stage]:,} rows -> {dst/f"synthetic_v6_stage{stage}_combined.csv"}')
if __name__=='__main__': main()
