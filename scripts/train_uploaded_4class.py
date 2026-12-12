"""Train an optional four-class baseline on the user-provided feature CSV.

The file has no participant identifiers or feature dictionary. This script
therefore deduplicates exact feature vectors, uses a stratified row split, and
labels all metrics as exploratory only. It does not claim patient-level validity.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import joblib
import sklearn
import scipy
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score, classification_report, confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

LABELS = {"Healthy":"Healthy", "Alzheimers":"Alzheimer's", "Parkinsons":"Parkinson's", "Epilepsy":"Epilepsy"}
SEED=42

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input',default='data/provided/neurological_4class_500.csv')
    p.add_argument('--output-dir',default='outputs/provided_4class')
    p.add_argument('--test-size',type=float,default=.25)
    a=p.parse_args()
    src=Path(a.input)
    if not src.exists(): raise SystemExit(f'Input not found: {src}')
    raw=pd.read_csv(src)
    if 'diagnosis' not in raw: raise SystemExit("Required label column 'diagnosis' is missing.")
    raw['diagnosis']=raw['diagnosis'].astype(str).str.strip()
    unknown=sorted(set(raw.diagnosis)-set(LABELS))
    if unknown: raise SystemExit(f'Unexpected diagnosis labels: {unknown}')
    raw['diagnosis']=raw.diagnosis.map(LABELS)
    features=[c for c in raw.columns if c!='diagnosis' and pd.api.types.is_numeric_dtype(raw[c])]
    if len(features)<5: raise SystemExit(f'Expected at least 5 numeric features; found {len(features)}')
    raw[features]=raw[features].replace([np.inf,-np.inf],np.nan)
    if raw[features].isna().all(axis=1).any(): raise SystemExit('At least one row has no usable feature values.')
    before=len(raw)
    # Exact duplicate vectors are removed to avoid the same row appearing in both partitions.
    data=raw.drop_duplicates(subset=features+['diagnosis']).reset_index(drop=True)
    counts=data.diagnosis.value_counts().to_dict()
    if set(counts)!=set(LABELS.values()) or min(counts.values())<10:
        raise SystemExit(f'Need at least 10 unique feature rows in each of four classes; found {counts}')
    X=data[features]; y=data.diagnosis
    Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=a.test_size,random_state=SEED,stratify=y)
    cv=StratifiedKFold(n_splits=min(5,int(ytr.value_counts().min())),shuffle=True,random_state=SEED)
    models={
      'logistic_regression':Pipeline([('imputer',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',LogisticRegression(max_iter=3000,class_weight='balanced',random_state=SEED))]),
      'random_forest':Pipeline([('imputer',SimpleImputer(strategy='median')),('model',RandomForestClassifier(n_estimators=400,min_samples_leaf=2,class_weight='balanced_subsample',random_state=SEED,n_jobs=-1))]),
      'extra_trees':Pipeline([('imputer',SimpleImputer(strategy='median')),('model',ExtraTreesClassifier(n_estimators=400,min_samples_leaf=2,class_weight='balanced',random_state=SEED,n_jobs=-1))]),
      'hist_gradient_boosting':Pipeline([('imputer',SimpleImputer(strategy='median')),('model',HistGradientBoostingClassifier(max_iter=150,learning_rate=.08,l2_regularization=1.0,random_state=SEED))]),
    }
    comparison=[]; fitted={}
    for name,model in models.items():
        scores=cross_val_score(model,Xtr,ytr,cv=cv,scoring='balanced_accuracy',n_jobs=1)
        model.fit(Xtr,ytr); fitted[name]=model
        comparison.append({'model':name,'training_cv_balanced_accuracy_mean':float(scores.mean()),'training_cv_balanced_accuracy_std':float(scores.std())})
    comparison.sort(key=lambda r:r['training_cv_balanced_accuracy_mean'],reverse=True)
    best=comparison[0]['model']; model=fitted[best]
    pred=model.predict(Xte); proba=model.predict_proba(Xte); classes=list(model.classes_)
    metrics={
      'task':'provided-four-class-feature-baseline','data_type':'user_provided_feature_csv','source_provenance':'unverified',
      'rows_original':int(before),'exact_duplicate_rows_removed':int(before-len(data)),'rows_after_deduplication':int(len(data)),
      'unique_feature_rows_by_class':{k:int(v) for k,v in counts.items()},
      'participant_ids_available':False,'split_unit':'deduplicated feature row; NOT participant-level',
      'train_rows':int(len(ytr)),'holdout_rows':int(len(yte)),'selected_model':best,
      'synthetic_holdout_accuracy':None,
      'holdout_accuracy':float(accuracy_score(yte,pred)),
      'holdout_balanced_accuracy':float(balanced_accuracy_score(yte,pred)),
      'holdout_macro_f1':float(f1_score(yte,pred,average='macro')),
      'holdout_roc_auc_ovr_macro':float(roc_auc_score(yte,proba,labels=classes,multi_class='ovr',average='macro')),
      'warning':'Exploratory feature-row metrics only. Source, feature meanings, EEG provenance and participant identities are unknown. Not clinical evidence.'
    }
    out=Path(a.output_dir); out.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,out/'model.joblib')
    (out/'feature_columns.json').write_text(json.dumps(features,indent=2))
    (out/'classes.json').write_text(json.dumps(classes,indent=2))
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2))
    (out/'model_comparison.json').write_text(json.dumps(comparison,indent=2))
    (out/'classification_report.json').write_text(json.dumps(classification_report(yte,pred,output_dict=True,zero_division=0),indent=2))
    pd.DataFrame(confusion_matrix(yte,pred,labels=classes),index=classes,columns=classes).to_csv(out/'confusion_matrix.csv')
    hold=Xte.copy(); hold.insert(0,'true_label',yte.values); hold.insert(1,'predicted_label',pred)
    for i,c in enumerate(classes): hold[f'score_{c}']=proba[:,i]
    hold.to_csv(out/'holdout_predictions.csv',index=False)
    card={
      'model_type':'exploratory multiclass baseline','data_type':'user-provided feature table','source_provenance':'unverified',
      'features':features,'label_mapping':LABELS,'participant_id_available':False,
      'deduplication':'exact duplicate feature vectors within same class removed before splitting',
      'intended_use':'software integration and exploratory baseline only',
      'prohibited_use':'clinical diagnosis, screening, treatment, triage, emergency decisions or claims of real-world accuracy',
      'library_versions':{'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__,'scikit_learn':sklearn.__version__,'joblib':joblib.__version__},
      'limitations':['feature definitions are absent','source dataset and collection protocol are unknown','no participant identifiers; participant-level leakage cannot be ruled out','no raw EEG is present','holdout metrics are not clinical performance']}
    (out/'model_card.json').write_text(json.dumps(card,indent=2))
    print(json.dumps(metrics,indent=2)); print(f'Artifacts: {out.resolve()}')
if __name__=='__main__': main()
