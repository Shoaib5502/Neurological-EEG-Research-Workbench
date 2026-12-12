"""Train a CHB-MIT ictal-vs-non-ictal research detector from official summary annotations.

This is seizure-event detection within a pediatric epilepsy cohort, NOT epilepsy diagnosis.
All recordings from the same person (including chb01/chb21) remain in one split.
"""
import argparse,re,json
from pathlib import Path
import numpy as np,pandas as pd,joblib,mne
from sklearn.ensemble import RandomForestClassifier,ExtraTreesClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import GroupShuffleSplit,StratifiedGroupKFold,RandomizedSearchCV
from sklearn.metrics import classification_report,confusion_matrix,balanced_accuracy_score,average_precision_score,roc_auc_score
from extract_features import feature_window

FILE_RE=re.compile(r'File Name:\s*(\S+\.edf)',re.I)
START_RE=re.compile(r'Seizure\s+\d+\s+Start Time:\s*(\d+)\s+seconds',re.I)
END_RE=re.compile(r'Seizure\s+\d+\s+End Time:\s*(\d+)\s+seconds',re.I)

def annotations(root):
 out={}
 for f in Path(root).rglob('*summary.txt'):
  txt=f.read_text(errors='ignore');blocks=re.split(r'(?=File Name:)',txt,flags=re.I)
  for b in blocks:
   fm=FILE_RE.search(b)
   if not fm:continue
   starts=[int(x) for x in START_RE.findall(b)];ends=[int(x) for x in END_RE.findall(b)]
   out[fm.group(1)]=list(zip(starts,ends))
 return out

def main():
 p=argparse.ArgumentParser();p.add_argument('--data-root',default='data/raw/chbmit');p.add_argument('--output-dir',default='outputs/model/chbmit-seizure');p.add_argument('--window-seconds',type=float,default=4);p.add_argument('--overlap',type=float,default=.5);p.add_argument('--max-recordings',type=int,default=0);a=p.parse_args()
 root=Path(a.data_root);ann=annotations(root)
 if not ann:raise SystemExit('No seizure intervals parsed. Ensure CHB-MIT summary.txt files are present.')
 files=sorted(root.rglob('*.edf'));files=[f for f in files if f.name in ann]
 if a.max_recordings:files=files[:a.max_recordings]
 rows=[]
 for i,f in enumerate(files):
  sid=next((x for x in f.parts if x.lower().startswith('chb')),'unknown');person='chb01' if sid.lower()=='chb21' else sid
  raw=None
  try:
   raw=mne.io.read_raw_edf(f,preload=True,verbose='ERROR');raw.pick_types(eeg=True,exclude='bads')
   if len(raw.ch_names)==0:continue
   raw.filter(.5,min(40,raw.info['sfreq']/2-1),verbose='ERROR');raw.resample(128,verbose='ERROR');sf=raw.info['sfreq'];x=raw.get_data(units='uV')
   n=int(a.window_seconds*sf);step=max(1,int(n*(1-a.overlap)))
   for st in range(0,x.shape[1]-n+1,step):
    center=(st+n/2)/sf;label=int(any(s<=center<=e for s,e in ann[f.name]))
    feats=feature_window(x[:,st:st+n],sf)
    rows.append({**feats,'person_id':person,'case_id':sid,'recording':f.name,'start_seconds':st/sf,'label':label})
   print(f'[{i+1}/{len(files)}] {f.name}: {len(ann[f.name])} annotated seizure interval(s)')
  except Exception as e:print('[ERROR]',f,e)
  finally:
   if raw is not None:raw.close()
 if not rows:raise SystemExit('No CHB-MIT feature windows extracted')
 df=pd.DataFrame(rows);out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True);df.to_csv(out/'window_features.csv',index=False)
 X=df.drop(columns=['person_id','case_id','recording','start_seconds','label']);y=df.label;groups=df.person_id
 if y.nunique()<2 or y.value_counts().min()<2:raise SystemExit('Need both ictal and non-ictal windows to train')
 # Group split prevents the same person leaking across train/test.
 split=GroupShuffleSplit(n_splits=1,test_size=.25,random_state=42);itr,ite=next(split.split(X,y,groups))
 Xtr,Xte,ytr,yte=X.iloc[itr],X.iloc[ite],y.iloc[itr],y.iloc[ite];gtr=groups.iloc[itr]
 if gtr.nunique()<3:raise SystemExit('Too few training patients for grouped CV')
 cv=StratifiedGroupKFold(n_splits=min(3,gtr.nunique()),shuffle=True,random_state=42)
 model=make_pipeline(SimpleImputer(strategy='median'),ExtraTreesClassifier(n_estimators=500,class_weight='balanced',n_jobs=-1,random_state=42))
 model.fit(Xtr,ytr);pred=model.predict(Xte);prob=model.predict_proba(Xte)[:,1]
 metrics={'task':'ictal-vs-non-ictal seizure-window detection','train_people':sorted(groups.iloc[itr].unique().tolist()),'holdout_people':sorted(groups.iloc[ite].unique().tolist()),'window_counts':df.label.value_counts().to_dict(),'balanced_accuracy':float(balanced_accuracy_score(yte,pred)),
  'roc_auc':float(roc_auc_score(yte,prob)) if yte.nunique()==2 else None,'average_precision':float(average_precision_score(yte,prob)),'classification_report':classification_report(yte,pred,output_dict=True,zero_division=0),
  'warning':'Retrospective CHB-MIT event detector; pediatric cohort only; not epilepsy diagnosis, not clinically validated.'}
 (out/'metrics.json').write_text(json.dumps(metrics,indent=2));pd.DataFrame(confusion_matrix(yte,pred),index=['non_ictal','ictal'],columns=['pred_non_ictal','pred_ictal']).to_csv(out/'confusion_matrix.csv')
 joblib.dump(model,out/'model.joblib');(out/'feature_columns.json').write_text(json.dumps(list(X.columns),indent=2));print(json.dumps(metrics,indent=2))
if __name__=='__main__':main()
