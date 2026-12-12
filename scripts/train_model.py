"""Train calibrated, participant-level EEG research classifiers.

All windows from a participant are aggregated before splitting. Hyperparameter
selection and calibration use training participants only. Holdout is untouched.
"""
import argparse,json,warnings
from pathlib import Path
import numpy as np,pandas as pd,joblib
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.feature_selection import VarianceThreshold
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.ensemble import ExtraTreesClassifier,RandomForestClassifier,HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split,StratifiedKFold,RandomizedSearchCV
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.metrics import (classification_report,confusion_matrix,accuracy_score,balanced_accuracy_score,
 f1_score,roc_auc_score,average_precision_score,brier_score_loss,precision_score,recall_score)

META={'dataset_id','subject_id','participant_id','label','recording_path','window_index','start_seconds','sampling_rate_hz','n_eeg_channels','qc_flag'}
SEED=42

def candidates():
    common=[('imputer',SimpleImputer(strategy='median')),('variance',VarianceThreshold())]
    return {
      'logistic_regression':(Pipeline(common+[('scale',StandardScaler()),('model',LogisticRegression(class_weight='balanced',max_iter=4000,random_state=SEED))]),{'model__C':[.01,.1,1,10,100]}),
      'rbf_svm':(Pipeline(common+[('scale',StandardScaler()),('model',SVC(kernel='rbf',class_weight='balanced',probability=True,random_state=SEED))]),{'model__C':[.1,1,10,100],'model__gamma':['scale','auto',.001,.01,.1]}),
      'random_forest':(Pipeline(common+[('model',RandomForestClassifier(class_weight='balanced',n_jobs=-1,random_state=SEED))]),{'model__n_estimators':[200,400,700],'model__max_depth':[None,3,5,8],'model__min_samples_leaf':[1,2,3,5],'model__max_features':['sqrt',.5,1.0]}),
      'extra_trees':(Pipeline(common+[('model',ExtraTreesClassifier(class_weight='balanced',n_jobs=-1,random_state=SEED))]),{'model__n_estimators':[200,400,700],'model__max_depth':[None,3,5,8],'model__min_samples_leaf':[1,2,3,5],'model__max_features':['sqrt',.5,1.0]}),
      'hist_gradient_boosting':(Pipeline(common+[('model',HistGradientBoostingClassifier(random_state=SEED))]),{'model__learning_rate':[.02,.05,.1],'model__max_iter':[100,200],'model__max_leaf_nodes':[7,15,31],'model__l2_regularization':[0,.1,1,10]})}

def main():
    p=argparse.ArgumentParser();p.add_argument('--features',required=True);p.add_argument('--output-dir',default='outputs/model')
    p.add_argument('--task',choices=['ad-vs-healthy','pd-vs-healthy'],required=True);p.add_argument('--test-size',type=float,default=.25)
    p.add_argument('--search-iterations',type=int,default=15);p.add_argument('--include-qc-flagged',action='store_true')
    a=p.parse_args()
    if not .15<=a.test_size<=.4:raise SystemExit('--test-size must be 0.15–0.40')
    df=pd.read_csv(a.features);ds='ds004504' if a.task=='ad-vs-healthy' else 'ds004584';pos="Alzheimer's" if a.task=='ad-vs-healthy' else "Parkinson's"
    df=df[(df.dataset_id==ds)&df.label.isin([pos,'Healthy'])].copy()
    if df.empty:raise SystemExit(f'No {a.task} data. Download dataset and extract features first.')
    if 'qc_flag' in df and not a.include_qc_flagged:
        flagged=int(df.qc_flag.fillna(False).astype(bool).sum());df=df[~df.qc_flag.fillna(False).astype(bool)].copy();print(f'Excluded {flagged} QC-flagged windows (review failures report).')
    if df.subject_id.isna().any():raise SystemExit('Missing subject_id; refusing to train')
    if (df.groupby('subject_id').label.nunique()>1).any():raise SystemExit('Conflicting labels within participant')
    if (df.groupby('subject_id').dataset_id.nunique()>1).any():raise SystemExit('Participant in multiple datasets')
    feats=[c for c in df.columns if c not in META and pd.api.types.is_numeric_dtype(df[c])]
    if len(feats)<3:raise SystemExit(f'Expected >=3 numeric features; found {len(feats)}')
    agg=df.groupby(['subject_id','participant_id','label'],dropna=False)[feats].median().reset_index()
    counts=agg.label.value_counts().to_dict()
    if len(counts)!=2 or min(counts.values())<12:raise SystemExit(f'Insufficient participants per class: {counts}; need >=12/class')
    X=agg[feats].replace([np.inf,-np.inf],np.nan);y=agg.label
    Xtr,Xte,ytr,yte,itr,ite=train_test_split(X,y,agg.index,test_size=a.test_size,random_state=SEED,stratify=y)
    folds=min(5,int(ytr.value_counts().min()))
    if folds<3:raise SystemExit('Need >=3 training participants per class for CV')
    cv=StratifiedKFold(n_splits=folds,shuffle=True,random_state=SEED);results=[];fitted={}
    for name,(pipe,space) in candidates().items():
        try:
            search=RandomizedSearchCV(pipe,space,n_iter=a.search_iterations,scoring='balanced_accuracy',cv=cv,random_state=SEED,n_jobs=-1,refit=True,error_score='raise')
            search.fit(Xtr,ytr);fitted[name]=search.best_estimator_;results.append({'model':name,'inner_cv_balanced_accuracy':float(search.best_score_),'best_params':search.best_params_})
            print(f'[OK] {name}: CV balanced accuracy {search.best_score_:.3f}')
        except Exception as e:warnings.warn(f'{name} failed: {e}')
    if not fitted:raise SystemExit('All model searches failed')
    best_name=max(results,key=lambda x:x['inner_cv_balanced_accuracy'])['model'];base=fitted[best_name]
    # Calibration uses only training participants; holdout is never used to fit calibrator.
    try:
        calibrated=CalibratedClassifierCV(estimator=base,method='sigmoid',cv=cv,ensemble=False);calibrated.fit(Xtr,ytr);model=calibrated;calibration='sigmoid CV calibration on training participants'
    except Exception as e:
        warnings.warn(f'Calibration failed; retaining uncalibrated model: {e}');model=base;calibration='not performed (calibration failure)'
    pred=model.predict(Xte);proba=model.predict_proba(Xte);pos_idx=list(model.classes_).index(pos);score=proba[:,pos_idx];ybin=(yte==pos).astype(int)
    out=Path(a.output_dir)/a.task;out.mkdir(parents=True,exist_ok=True)
    metrics={'task':a.task,'dataset':ds,'research_only':True,'positive_class':pos,'participant_counts':counts,'train_participants':len(Xtr),'holdout_participants':len(Xte),
      'selected_model':best_name,'selection':'training-only stratified CV balanced accuracy','holdout_accuracy':float(accuracy_score(yte,pred)),
      'holdout_balanced_accuracy':float(balanced_accuracy_score(yte,pred)),'holdout_macro_f1':float(f1_score(yte,pred,average='macro')),
      'positive_precision':float(precision_score(ybin,(pred==pos).astype(int),zero_division=0)),'positive_recall_sensitivity':float(recall_score(ybin,(pred==pos).astype(int),zero_division=0)),
      'holdout_roc_auc':float(roc_auc_score(ybin,score)),'holdout_average_precision':float(average_precision_score(ybin,score)),
      'holdout_brier_score':float(brier_score_loss(ybin,score)),'calibration':calibration,
      'qc_flagged_windows_excluded':int(flagged) if 'flagged' in locals() else 0,
      'warning':'Exploratory retrospective research only. Not validated for diagnosis or patient-care decisions.'}
    (out/'metrics.json').write_text(json.dumps(metrics,indent=2));(out/'model_comparison.json').write_text(json.dumps(sorted(results,key=lambda r:r['inner_cv_balanced_accuracy'],reverse=True),indent=2))
    (out/'classification_report.json').write_text(json.dumps(classification_report(yte,pred,output_dict=True,zero_division=0),indent=2))
    labels=[pos,'Healthy'];pd.DataFrame(confusion_matrix(yte,pred,labels=labels),index=labels,columns=labels).to_csv(out/'confusion_matrix.csv')
    frac_pos,mean_pred=calibration_curve(ybin,score,n_bins=min(5,max(2,len(yte)//3)),strategy='quantile')
    (out/'calibration_curve.json').write_text(json.dumps({'fraction_positive':frac_pos.tolist(),'mean_predicted_probability':mean_pred.tolist()},indent=2))
    pd.DataFrame({'subject_id':agg.loc[ite,'subject_id'].values,'true_label':yte.values,'predicted_label':pred,'positive_class_calibrated_score':score}).to_csv(out/'holdout_predictions.csv',index=False)
    joblib.dump(model,out/'model.joblib');(out/'feature_columns.json').write_text(json.dumps(feats,indent=2))
    card={'model_name':best_name,'task':a.task,'dataset':ds,'unit_of_analysis':'participant; median of non-flagged EEG window features','split':'stratified participant-level holdout; tuning and calibration on training participants only','calibration':calibration,'input_features':feats,'intended_use':'reproducible EEG research only','prohibited_use':'clinical diagnosis, screening, treatment, triage or emergency decisions','limitations':['small retrospective cohort','single-dataset holdout, not external validation','signal QC flags are heuristic and require expert review','calibrated scores are not clinical risk estimates']}
    (out/'model_card.json').write_text(json.dumps(card,indent=2));print('\nHOLDOUT METRICS (participants):');print(json.dumps(metrics,indent=2));print(f'Artifacts: {out.resolve()}')
if __name__=='__main__':main()
