import argparse
from pathlib import Path
import pandas as pd
import yaml

EEG_EXTS = {'.edf', '.set', '.vhdr', '.fif', '.bdf'}

def find_subject(path: Path, dataset: str):
    parts = list(path.parts)
    for part in reversed(parts):
        if part.startswith('sub-') or (dataset == 'chbmit' and part.lower().startswith('chb')):
            return part
    return path.stem.split('_')[0]

def main():
    p = argparse.ArgumentParser(description='Build explicit, auditable recording-level manifest.')
    p.add_argument('--data-root', default='data/raw'); p.add_argument('--config', required=True)
    p.add_argument('--output', default='data/processed/recordings_manifest.csv')
    a = p.parse_args(); root = Path(a.data_root); cfg = yaml.safe_load(Path(a.config).read_text())
    rows=[]
    for ds in ['ds004504','ds004584']:
        base=root/ds
        if not base.exists(): print(f'[WARN] Missing {base}; skipping'); continue
        spec=cfg.get('datasets',{}).get(ds)
        if not spec: raise SystemExit(f'Missing explicit config for {ds}')
        tables=list(base.rglob(spec.get('participant_file','participants.tsv')))
        if not tables: raise SystemExit(f'No participants.tsv found for {ds}')
        if len(tables)>1: print(f'[WARN] Multiple participant tables for {ds}; using {tables[0]}')
        tab=pd.read_csv(tables[0],sep='\t',dtype=str).fillna('')
        idc=spec['participant_id_column']; lc=spec['label_column']
        if idc not in tab or lc not in tab: raise SystemExit(f'{ds}: configured columns {idc}/{lc} not found; inspect participants.tsv')
        mapping={str(k):str(v) for k,v in spec['label_map'].items()}
        label_by_id={str(r[idc]):mapping.get(str(r[lc]),'UNMAPPED') for _,r in tab.iterrows()}
        for f in base.rglob('*'):
            if 'derivatives' in f.parts:
                continue
            if f.is_file() and f.suffix.lower() in EEG_EXTS:
                sid=find_subject(f,ds); label=label_by_id.get(sid,'UNMAPPED')
                # Some BIDS participant identifiers differ only by prefix formatting.
                if label=='UNMAPPED':
                    key=next((k for k in label_by_id if k.replace('sub-','')==sid.replace('sub-','')),None)
                    if key: label=label_by_id[key]
                rows.append({'dataset_id':ds,'subject_id':f'{ds}:{sid}','participant_id':sid,
                             'recording_path':str(f.resolve()),'label':label,'label_source':'participants.tsv',
                             'task':'rest','cohort_note':'OpenNeuro cohort; inspect acquisition protocol'})
    # CHB-MIT: all subjects belong to a pediatric intractable-seizure cohort.
    chb=root/'chbmit'
    if chb.exists():
        spec=cfg.get('chbmit',{}); cohort='CHB_SEIZURE_COHORT_NOT_DIAGNOSIS'
        for f in chb.rglob('*.edf'):
            sid=find_subject(f,'chbmit')
            # PhysioNet documents chb21 as a later recording of the same person as chb01.
            person_id='chb01' if sid.lower()=='chb21' else sid
            rows.append({'dataset_id':'chbmit','subject_id':f'chbmit:{person_id}','participant_id':sid,
                         'recording_path':str(f.resolve()),'label':cohort,'label_source':'CHB-MIT cohort membership only; not ictal/interictal event annotation',
                         'task':'longitudinal clinical EEG','cohort_note':'Pediatric intractable-seizure cohort; no healthy controls'})
    if not rows: raise SystemExit('No EEG recordings found. Check data/raw folder structure.')
    df=pd.DataFrame(rows)
    df=df[df.label!='EXCLUDE'].copy()
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True); df.to_csv(out,index=False)
    print(df.groupby(['dataset_id','label']).size().to_string())
    print(f'\nRows: {len(df)} | unmapped: {(df.label=="UNMAPPED").sum()} | saved: {out}')
    if (df.label=='UNMAPPED').any(): print('[ACTION REQUIRED] Fix label mappings before feature extraction.')
if __name__=='__main__': main()
