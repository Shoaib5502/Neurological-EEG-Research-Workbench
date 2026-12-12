"""Train research-only models from generated synthetic EEG feature CSVs.

One row per synthetic participant is used for splitting/evaluation. All reported
metrics are synthetic-only software-development diagnostics, never clinical evidence.
"""
import argparse, json, warnings
from pathlib import Path
import joblib
import sklearn
import scipy
import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, f1_score,
    classification_report, confusion_matrix, roc_auc_score, average_precision_score)
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, label_binarize

TASKS = {
    'dementia-3class': 'data/synthetic/dementia-3class_features.csv',
    'pd-vs-healthy': 'data/synthetic/pd-vs-healthy_features.csv',
    'chbmit-seizure': 'data/synthetic/chbmit-seizure_features.csv',
}
META = {'dataset_id','subject_id','participant_id','label','recording_path','window_index','start_seconds','sampling_rate_hz','n_eeg_channels','qc_flag'}
SEED=42

def candidates(seed):
    return {
      'logistic_regression': Pipeline([('imputer',SimpleImputer(strategy='median')),('scale',StandardScaler()),('model',LogisticRegression(max_iter=3000,class_weight='balanced',random_state=seed))]),
      'random_forest': Pipeline([('imputer',SimpleImputer(strategy='median')),('model',RandomForestClassifier(n_estimators=350,min_samples_leaf=2,class_weight='balanced_subsample',random_state=seed,n_jobs=-1))]),
      'extra_trees': Pipeline([('imputer',SimpleImputer(strategy='median')),('model',ExtraTreesClassifier(n_estimators=350,min_samples_leaf=2,class_weight='balanced',random_state=seed,n_jobs=-1))]),
      'hist_gradient_boosting': Pipeline([('imputer',SimpleImputer(strategy='median')),('model',HistGradientBoostingClassifier(max_iter=150,learning_rate=.08,l2_regularization=1.0,random_state=seed))]),
    }

def main():
    p=argparse.ArgumentParser(); p.add_argument('--task',choices=list(TASKS)+['all'],default='all'); p.add_argument('--features-dir',default='data/synthetic'); p.add_argument('--output-dir',default='outputs/synthetic_models'); p.add_argument('--test-size',type=float,default=.25)
    a=p.parse_args(); tasks=list(TASKS) if a.task=='all' else [a.task]
    for task in tasks:
        src=Path(a.features_dir)/f'{task}_features.csv'
        if not src.exists(): raise SystemExit(f'Missing {src}; run scripts/generate_synthetic_data.py first.')
        df=pd.read_csv(src)
        if df.empty or df.subject_id.isna().any(): raise SystemExit(f'Invalid feature file: {src}')
        if df.groupby('subject_id').label.nunique().gt(1).any(): raise SystemExit('A synthetic subject has conflicting labels.')
        features=[c for c in df.columns if c not in META and not c.startswith('qc_') and pd.api.types.is_numeric_dtype(df[c])]
        if len(features)<5: raise SystemExit(f'Expected at least 5 numeric features, got {len(features)}')
        # Aggregate windows before any split: no windows from one subject can cross partitions.
        subjects=df.groupby(['subject_id','label'],as_index=False)[features].median()
        X=subjects[features].replace([np.inf,-np.inf],np.nan); y=subjects.label
        counts=y.value_counts().to_dict()
        if min(counts.values())<12: raise SystemExit(f'Need >=12 participants per class; got {counts}')
        Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=a.test_size,random_state=SEED,stratify=y)
        folds=min(5,int(ytr.value_counts().min()))
        cv=StratifiedKFold(n_splits=folds,shuffle=True,random_state=SEED)
        comparison=[]; fitted={}
        for name,est in candidates(SEED).items():
            try:
                scores=cross_val_score(est,Xtr,ytr,cv=cv,scoring='balanced_accuracy',n_jobs=1)
                est.fit(Xtr,ytr); fitted[name]=est
                comparison.append({'model':name,'training_cv_balanced_accuracy_mean':float(scores.mean()),'training_cv_balanced_accuracy_std':float(scores.std())})
            except Exception as e: warnings.warn(f'{name} failed for {task}: {e}')
        if not fitted: raise SystemExit(f'All model candidates failed for {task}')
        best=max(comparison,key=lambda r:r['training_cv_balanced_accuracy_mean'])['model']; model=fitted[best]
        pred=model.predict(Xte); proba=model.predict_proba(Xte); classes=list(model.classes_)
        if len(classes) == 2:
            auc = roc_auc_score((yte == classes[1]).astype(int), proba[:, 1])
        else:
            auc = roc_auc_score(yte, proba, labels=classes, multi_class='ovr', average='macro')
        metrics={'task':task,'data_type':'synthetic','real_patient_data_used':False,'synthetic_participants_by_class':counts,
          'train_participants':int(len(ytr)),'holdout_participants':int(len(yte)),'selected_model':best,
          'selection':'training-only stratified CV balanced accuracy','synthetic_holdout_accuracy':float(accuracy_score(yte,pred)),
          'synthetic_holdout_balanced_accuracy':float(balanced_accuracy_score(yte,pred)),
          'synthetic_holdout_macro_f1':float(f1_score(yte,pred,average='macro')),
          'synthetic_holdout_roc_auc_ovr':float(auc),
          'warning':'These metrics measure performance only on this simulator-generated dataset. They are not estimates of real-world or clinical performance.'}
        out=Path(a.output_dir)/task; out.mkdir(parents=True,exist_ok=True)
        joblib.dump(model,out/'model.joblib')
        (out/'feature_columns.json').write_text(json.dumps(features,indent=2))
        (out/'classes.json').write_text(json.dumps(classes,indent=2))
        (out/'metrics.json').write_text(json.dumps(metrics,indent=2))
        (out/'model_comparison.json').write_text(json.dumps(sorted(comparison,key=lambda r:r['training_cv_balanced_accuracy_mean'],reverse=True),indent=2))
        (out/'classification_report.json').write_text(json.dumps(classification_report(yte,pred,output_dict=True,zero_division=0),indent=2))
        pd.DataFrame(confusion_matrix(yte,pred,labels=classes),index=classes,columns=classes).to_csv(out/'confusion_matrix.csv')
        hold=pd.DataFrame({'subject_id':subjects.loc[yte.index,'subject_id'].values,'true_label':yte.values,'predicted_label':pred})
        for i,c in enumerate(classes): hold[f'score_{c}']=proba[:,i]
        hold.to_csv(out/'synthetic_holdout_predictions.csv',index=False)
        card={'task':task,'data_type':'synthetic','model':best,'split_unit':'synthetic participant','feature_aggregation':'median across windows per participant before split',
          'source_dataset_metadata_used_only_as_reference':True,'class_distributions_fitted_from_real_eeg':False,
          'intended_use':'software development, pipeline tests and synthetic-method experiments only',
          'prohibited_use':'clinical diagnosis, screening, treatment, triage, emergency decisions, or claims of real-world accuracy',
          'library_versions':{'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__,'scikit_learn':sklearn.__version__,'joblib':joblib.__version__},
          'limitations':['simulator class profiles are manually specified assumptions','no real EEG recordings were used','synthetic holdout metrics do not establish external validity','real EEG domain shift and acquisition artifacts are not adequately represented']}
        (out/'model_card.json').write_text(json.dumps(card,indent=2))
        print(f'\n{task}: selected={best}; participants={len(subjects)}; holdout={len(yte)}')
        print(json.dumps(metrics,indent=2)); print(f'Artifacts: {out.resolve()}')
if __name__=='__main__': main()
