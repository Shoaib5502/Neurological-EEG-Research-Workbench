"""Generate SHAP explanations for a trained research model when SHAP is installed."""
import argparse,json
from pathlib import Path
import joblib,numpy as np,pandas as pd

def main():
 p=argparse.ArgumentParser();p.add_argument('--model-dir',required=True);p.add_argument('--features',required=True);p.add_argument('--output-dir',default='outputs/explanations');p.add_argument('--max-samples',type=int,default=100);a=p.parse_args()
 try:import shap
 except ImportError:raise SystemExit('Install optional dependency with: pip install shap')
 d=Path(a.model_dir);model=joblib.load(d/'model.joblib');cols=json.loads((d/'feature_columns.json').read_text());df=pd.read_csv(a.features)
 if 'subject_id' in df:df=df.groupby('subject_id')[cols].median()
 X=df[cols].replace([np.inf,-np.inf],np.nan).head(a.max_samples)
 # Generic model-agnostic SHAP explainer supports calibrated sklearn pipelines.
 background=X.sample(min(30,len(X)),random_state=42) if len(X)>1 else X
 explainer=shap.Explainer(model.predict_proba,background);sv=explainer(X)
 out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
 values=np.asarray(sv.values)
 if values.ndim==3:values=values[:,:,1]
 importance=pd.DataFrame({'feature':cols,'mean_abs_shap':np.abs(values).mean(axis=0)}).sort_values('mean_abs_shap',ascending=False)
 importance.to_csv(out/'shap_feature_importance.csv',index=False)
 (out/'explanation_metadata.json').write_text(json.dumps({'samples_explained':len(X),'method':'model-agnostic SHAP on predict_proba','warning':'Associational model explanation; not causal or clinical evidence.'},indent=2))
 print(importance.head(20).to_string(index=False))
if __name__=='__main__':main()
