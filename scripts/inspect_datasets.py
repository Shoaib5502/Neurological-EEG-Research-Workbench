import argparse, json
from pathlib import Path
import pandas as pd

EEG_EXTS = {'.edf', '.set', '.vhdr', '.fif', '.bdf'}

def main():
    p = argparse.ArgumentParser(description='Inventory EEG dataset files and participant tables.')
    p.add_argument('--data-root', default='data/raw')
    p.add_argument('--output', default='outputs/dataset_inventory.json')
    a = p.parse_args(); root = Path(a.data_root)
    report = {'root': str(root.resolve()), 'datasets': {}}
    for ds in ['chbmit', 'ds004584', 'ds004504']:
        d = root / ds
        files = [x for x in d.rglob('*') if x.is_file()] if d.exists() else []
        eeg = [x for x in files if x.suffix.lower() in EEG_EXTS]
        tsvs = [x for x in files if x.name.lower() == 'participants.tsv']
        entry = {'exists': d.exists(), 'file_count': len(files), 'eeg_count': len(eeg),
                 'eeg_examples': [str(x.relative_to(root)) for x in eeg[:20]],
                 'participant_tables': []}
        for t in tsvs:
            try:
                df = pd.read_csv(t, sep='\t')
                entry['participant_tables'].append({'path': str(t), 'rows': len(df),
                    'columns': list(df.columns), 'first_rows': df.head(5).fillna('').to_dict('records'),
                    'unique_values': {c: df[c].dropna().astype(str).unique()[:30].tolist() for c in df.columns if c != 'participant_id'}})
            except Exception as e: entry['participant_tables'].append({'path': str(t), 'error': str(e)})
        report['datasets'][ds] = entry
    out = Path(a.output); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str))
    print(f'\nSaved: {out}')
if __name__ == '__main__': main()
