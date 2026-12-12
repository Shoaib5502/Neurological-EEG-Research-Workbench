"""Evaluate a frozen model on a separately sourced feature CSV; never refits."""
import argparse,json
from pathlib import Path
import joblib,numpy as np,pandas as pd
from sklearn.metrics import classification_report,confusion_matrix,balanced_accuracy_score,roc_auc_score,brier_score_loss

def main():
 p=argparse.ArgumentParser();p.add_argument('--model-dir',required=True);p.add_argument('--features',required=True);p.add_argument('--output-dir',default='outputs/external_validation');p.add_argument('--dataset-id',default='external');a=p.parse_args()
 d=Path(a.model_dir);model=joblib.load(d/'model.joblib');cols=json.loads((d/'feature_columns.json').read_text());df=pd.read_csv(a.features)
 if 'dataset_id' in df:df=df[df.dataset_id.astype(str)==a.dataset_id].copy()
 if 'subject_id' not in df or 'label' not in df:raise SystemExit('External file must include subject_id and ground-truth label columns')
 missing=[c for c in cols if c not in df]
 if missing:raise SystemExit(f'Missing model features: {missing}')
 if df.groupby('subject_id').label.nunique().gt(1).any():raise SystemExit('Conflicting labels for an external participant')
 X=df.groupby('subject_id')[cols].median().replace([np.inf,-np.inf],np.nan);y=df.groupby('subject_id').label.first().reindex(X.index)
 pred=model.predict(X);out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
 report={'dataset_id':a.dataset_id,'participants':len(y),'label_counts':y.value_counts().to_dict(),'balanced_accuracy':float(balanced_accuracy_score(y,pred)),
  'classification_report':classification_report(y,pred,output_dict=True,zero_division=0),'warning':'External validation only if participants, source site, acquisition and labels are genuinely independent of training data.'}
 if hasattr(model,'predict_proba') and len(model.classes_)==2 and set(y.unique())==set(model.classes_):
  positive=model.classes_[1];score=model.predict_proba(X)[:,1];yb=(y==positive).astype(int);report['roc_auc']=float(roc_auc_score(yb,score));report['brier_score']=float(brier_score_loss(yb,score))
 (out/'external_metrics.json').write_text(json.dumps(report,indent=2));pd.DataFrame({'subject_id':y.index,'true_label':y.values,'prediction':pred}).to_csv(out/'external_predictions.csv',index=False)
 print(json.dumps(report,indent=2))
if __name__=='__main__':main()
