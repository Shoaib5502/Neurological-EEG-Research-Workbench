"""Extract EEG window features with explicit signal-quality annotations.

This is a reproducible research preprocessing pipeline, not a clinical EEG QC system.
"""
import argparse, warnings, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.signal import welch
from scipy.integrate import trapezoid
from scipy.stats import skew, kurtosis
import mne

BANDS={'delta':(0.5,4),'theta':(4,8),'alpha':(8,13),'beta':(13,30),'gamma':(30,40)}

def _integrate(y, x, axis=-1):
    # np.trapezoid was added in NumPy 2.0; np.trapz remains compatible with NumPy 1.24+.
    return trapezoid(y, x, axis=axis)

def read_raw(path):
    ext=Path(path).suffix.lower()
    readers={'.edf':mne.io.read_raw_edf,'.set':mne.io.read_raw_eeglab,'.vhdr':mne.io.read_raw_brainvision,
             '.bdf':mne.io.read_raw_bdf,'.fif':mne.io.read_raw_fif}
    if ext not in readers: raise ValueError(f'Unsupported EEG format: {ext}')
    return readers[ext](path,preload=True,verbose='ERROR')

def feature_window(x, sf):
    x=np.asarray(x,dtype=np.float64)
    if x.ndim!=2 or x.shape[0]<1 or x.shape[1]<8: raise ValueError('Expected channels x samples EEG array')
    feats={}
    funcs=[('mean',np.mean),('std',np.std),('rms',lambda z:np.sqrt(np.mean(z*z))),
      ('skew',lambda z:skew(z,axis=-1,bias=False)),('kurtosis',lambda z:kurtosis(z,axis=-1,bias=False)),
      ('line_length',lambda z:np.mean(np.abs(np.diff(z,axis=-1)),axis=-1)),
      ('hjorth_activity',lambda z:np.var(z,axis=-1)),
      ('hjorth_mobility',lambda z:np.sqrt(np.var(np.diff(z,axis=-1),axis=-1)/(np.var(z,axis=-1)+1e-12)))]
    for name,fn in funcs:
        v=np.atleast_1d(fn(x)); v=np.nan_to_num(v, nan=0.0, posinf=0.0, neginf=0.0); feats[name+'_median']=float(np.nanmedian(v)); feats[name+'_iqr']=float(np.nanpercentile(v,75)-np.nanpercentile(v,25))
    freqs,psd=welch(x,fs=sf,nperseg=min(x.shape[-1],max(8,int(sf*2))),axis=-1)
    total=_integrate(psd,freqs,axis=-1)+1e-12
    for name,(lo,hi) in BANDS.items():
        mask=(freqs>=lo)&(freqs<hi)
        bp=_integrate(psd[:,mask],freqs[mask],axis=-1) if mask.sum()>1 else np.zeros(x.shape[0])
        feats[f'{name}_power_median']=float(np.nanmedian(bp)); feats[f'{name}_relative_power_median']=float(np.nanmedian(bp/total))
    p=psd/(psd.sum(axis=-1,keepdims=True)+1e-12)
    feats['spectral_entropy_median']=float(np.nanmedian(-np.sum(p*np.log(p+1e-12),axis=-1)))
    # Transparent QC indicators. Thresholds are flags for review, not automatic clinical rejection.
    ptp=np.ptp(x,axis=-1); rms=np.sqrt(np.mean(x*x,axis=-1))
    feats['qc_flat_channel_fraction']=float(np.mean(np.std(x,axis=-1)<1e-3))
    feats['qc_high_amplitude_channel_fraction']=float(np.mean(ptp>500.0)) # data are converted to microvolts
    feats['qc_nonfinite_fraction']=float(np.mean(~np.isfinite(x)))
    feats['qc_median_channel_rms_uv']=float(np.median(rms))
    feats['qc_median_channel_ptp_uv']=float(np.median(ptp))
    return feats

def main():
    p=argparse.ArgumentParser(); p.add_argument('--manifest',required=True); p.add_argument('--output',default='data/processed/eeg_features.csv')
    p.add_argument('--window-seconds',type=float,default=4); p.add_argument('--overlap',type=float,default=.5); p.add_argument('--max-recordings',type=int,default=0)
    p.add_argument('--target-sfreq',type=float,default=128); p.add_argument('--low-hz',type=float,default=.5); p.add_argument('--high-hz',type=float,default=40)
    a=p.parse_args(); man=pd.read_csv(a.manifest); rows=[]; failures=[]
    if a.window_seconds<=0 or not 0<=a.overlap<1: raise SystemExit('window-seconds must be >0 and overlap in [0,1)')
    if a.max_recordings: man=man.head(a.max_recordings)
    for i,r in man.iterrows():
        raw=None
        try:
            raw=read_raw(r.recording_path); raw.pick_types(eeg=True,exclude='bads')
            if len(raw.ch_names)==0: raise ValueError('No EEG channels found')
            sf=float(raw.info['sfreq']); hi=min(a.high_hz,sf/2-1)
            if hi<=a.low_hz: raise ValueError(f'Sampling rate {sf} too low for requested passband')
            raw.filter(a.low_hz,hi,method='fir',verbose='ERROR')
            if a.target_sfreq and sf!=a.target_sfreq: raw.resample(a.target_sfreq,verbose='ERROR')
            sf=float(raw.info['sfreq']); data=raw.get_data(units='uV')
            n=int(round(a.window_seconds*sf)); step=max(1,int(round(n*(1-a.overlap))))
            if data.shape[1]<n: raise ValueError('Recording shorter than one analysis window')
            for wi,start in enumerate(range(0,data.shape[1]-n+1,step)):
                chunk=data[:,start:start+n]
                if not np.isfinite(chunk).all():
                    chunk=np.nan_to_num(chunk,nan=0.0,posinf=0.0,neginf=0.0)
                feats=feature_window(chunk,sf)
                # A QC flag is retained, not silently dropped. Review flagged windows before training.
                qc_flag=bool(feats['qc_flat_channel_fraction']>0 or feats['qc_high_amplitude_channel_fraction']>0.25 or feats['qc_nonfinite_fraction']>0)
                rows.append({**feats,'dataset_id':r.dataset_id,'subject_id':r.subject_id,'participant_id':r.participant_id,
                  'label':r.label,'recording_path':r.recording_path,'window_index':wi,'start_seconds':start/sf,
                  'sampling_rate_hz':sf,'n_eeg_channels':data.shape[0],'qc_flag':qc_flag})
            print(f'[{i+1}/{len(man)}] OK {r.subject_id}')
        except Exception as e:
            failures.append({'recording_path':str(r.recording_path),'subject_id':str(r.get('subject_id','')),'error':str(e)})
            print(f'[ERROR] {r.recording_path}: {e}')
        finally:
            if raw is not None: raw.close()
    if not rows: raise SystemExit('No features extracted; check manifest, formats and dependencies.')
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True); pd.DataFrame(rows).to_csv(out,index=False)
    failpath=out.with_name(out.stem+'_failures.json'); failpath.write_text(json.dumps(failures,indent=2))
    print(f'Extracted {len(rows)} windows from {len(set(x["subject_id"] for x in rows))} subjects -> {out}')
    print(f'QC flagged windows: {sum(bool(x["qc_flag"]) for x in rows)}; failed recordings: {len(failures)}; failures: {failpath}')
if __name__=='__main__': main()
