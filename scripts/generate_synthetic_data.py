"""Generate reference-informed *synthetic* EEG windows for software development.

No patient recordings are loaded. Class effects are explicit simulation assumptions,
not estimates fitted to the source cohorts. Outputs are unsuitable for clinical claims.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.signal import welch
from scipy.integrate import trapezoid
from scipy.stats import skew, kurtosis

FS = 128
WINDOW_SECONDS = 4
BANDS = {"delta": (0.5, 4), "theta": (4, 8), "alpha": (8, 13), "beta": (13, 30), "gamma": (30, 40)}
TASKS = {
    "dementia-3class": {"classes": ["Healthy", "Alzheimer's", "FTD"], "channels": 19, "dataset_reference": "ds004504 v1.0.9"},
    "pd-vs-healthy": {"classes": ["Healthy", "Parkinson's"], "channels": 64, "dataset_reference": "ds004584 v1.0.0"},
    "chbmit-seizure": {"classes": ["Non-ictal", "Ictal"], "channels": 23, "dataset_reference": "CHB-MIT v1.0.0"},
}

# Illustrative parameters chosen to create plausible, overlapping spectral variation.
# They are not measured class means from the source datasets.
PROFILES = {
    "Healthy":       {"delta": .22, "theta": .18, "alpha": .34, "beta": .20, "gamma": .06, "noise": .23, "entropy": 1.00},
    "Alzheimer's":   {"delta": .27, "theta": .25, "alpha": .23, "beta": .19, "gamma": .06, "noise": .25, "entropy": .91},
    "FTD":           {"delta": .25, "theta": .27, "alpha": .24, "beta": .18, "gamma": .06, "noise": .27, "entropy": .94},
    "Parkinson's":   {"delta": .23, "theta": .21, "alpha": .27, "beta": .23, "gamma": .06, "noise": .24, "entropy": .97},
    "Non-ictal":     {"delta": .24, "theta": .20, "alpha": .30, "beta": .20, "gamma": .06, "noise": .28, "entropy": .98},
    "Ictal":         {"delta": .20, "theta": .22, "alpha": .20, "beta": .26, "gamma": .12, "noise": .42, "entropy": .88},
}

def extract_features(x: np.ndarray, sf: int = FS) -> dict:
    x = np.asarray(x, dtype=np.float64)
    feats = {}
    funcs = {
        "mean": lambda z: np.mean(z, axis=-1),
        "std": lambda z: np.std(z, axis=-1),
        "rms": lambda z: np.sqrt(np.mean(z*z, axis=-1)),
        "skew": lambda z: skew(z, axis=-1, bias=False),
        "kurtosis": lambda z: kurtosis(z, axis=-1, bias=False),
        "line_length": lambda z: np.mean(np.abs(np.diff(z, axis=-1)), axis=-1),
        "hjorth_activity": lambda z: np.var(z, axis=-1),
        "hjorth_mobility": lambda z: np.sqrt(np.var(np.diff(z, axis=-1), axis=-1)/(np.var(z, axis=-1)+1e-12)),
    }
    for name, fn in funcs.items():
        v = np.nan_to_num(np.atleast_1d(fn(x)), nan=0, posinf=0, neginf=0)
        feats[name+"_median"] = float(np.median(v))
        feats[name+"_iqr"] = float(np.percentile(v, 75)-np.percentile(v, 25))
    freqs, psd = welch(x, fs=sf, nperseg=min(x.shape[-1], sf*2), axis=-1)
    total = trapezoid(psd, freqs, axis=-1) + 1e-12
    for name, (lo, hi) in BANDS.items():
        mask = (freqs >= lo) & (freqs < hi)
        bp = trapezoid(psd[:, mask], freqs[mask], axis=-1) if mask.sum() > 1 else np.zeros(x.shape[0])
        feats[f"{name}_power_median"] = float(np.median(bp))
        feats[f"{name}_relative_power_median"] = float(np.median(bp/total))
    p = psd/(psd.sum(axis=-1, keepdims=True)+1e-12)
    feats["spectral_entropy_median"] = float(np.median(-np.sum(p*np.log(p+1e-12), axis=-1)))
    ptp = np.ptp(x, axis=-1); rms = np.sqrt(np.mean(x*x, axis=-1))
    feats["qc_flat_channel_fraction"] = float(np.mean(np.std(x, axis=-1)<1e-3))
    feats["qc_high_amplitude_channel_fraction"] = float(np.mean(ptp>500))
    feats["qc_nonfinite_fraction"] = float(np.mean(~np.isfinite(x)))
    feats["qc_median_channel_rms_uv"] = float(np.median(rms))
    feats["qc_median_channel_ptp_uv"] = float(np.median(ptp))
    # Mean absolute inter-channel correlation is a descriptive simulation feature.
    corr = np.corrcoef(x)
    upper = corr[np.triu_indices_from(corr, k=1)] if x.shape[0] > 1 else np.array([0.])
    feats["mean_abs_channel_correlation"] = float(np.nan_to_num(np.mean(np.abs(upper))))
    return feats

def simulate_window(label: str, channels: int, rng: np.random.Generator, subject_shift: dict) -> np.ndarray:
    n = FS * WINDOW_SECONDS
    t = np.arange(n)/FS
    profile = PROFILES[label]
    # Subject-level variation is shared by all windows from the same simulated person.
    band_weights = {k: max(.015, profile[k]*subject_shift.get(k, 1.0)*rng.lognormal(0, .10)) for k in BANDS}
    norm = sum(band_weights.values())
    band_weights = {k: v/norm for k,v in band_weights.items()}
    data = np.zeros((channels, n), dtype=np.float64)
    for ch in range(channels):
        signal = np.zeros(n)
        for band, (lo, hi) in BANDS.items():
            f = rng.uniform(lo+.2, hi-.2)
            phase = rng.uniform(0, 2*np.pi)
            amp = rng.lognormal(np.log(9.0*np.sqrt(band_weights[band])), .20)
            # A small number of harmonics creates non-sinusoidal EEG-like morphology.
            signal += amp*np.sin(2*np.pi*f*t+phase)
            if band in ("delta", "theta", "alpha"):
                signal += .18*amp*np.sin(2*np.pi*min(hi-.1,2*f)*t+phase/2)
        noise_scale = (2.5 + 4*profile["noise"])*rng.lognormal(0,.15)
        signal += rng.normal(0, noise_scale, n)
        # Occasional artifacts are independent of diagnosis to avoid a shortcut label.
        if rng.random() < .08:
            start = int(rng.integers(0, n-20)); signal[start:start+20] += rng.normal(0, 35, 20)
        data[ch] = signal
    if label == "Ictal":
        # Rhythmic evolving burst: simulated event morphology, not a clinical seizure model.
        start = int(rng.integers(FS//2, FS*2)); duration = int(rng.integers(FS//2, FS*2))
        end = min(n, start+duration)
        burst_t = t[start:end]
        for ch in range(channels):
            f0 = rng.uniform(5, 14)
            envelope = np.linspace(.4, 1.4, end-start)
            data[ch, start:end] += envelope*rng.uniform(15,28)*np.sin(2*np.pi*f0*burst_t+rng.uniform(0,2*np.pi))
    return data

def generate_task(task: str, subjects_per_class: int, windows_per_subject: int, seed: int) -> pd.DataFrame:
    cfg = TASKS[task]; rng = np.random.default_rng(seed); rows=[]
    for label in cfg["classes"]:
        for person in range(subjects_per_class):
            safe_label = label.replace(" ", "_").replace("'", "")
            subject_id = f"SYN-{task}-{safe_label}-{person+1:04d}"
            # A persistent, mild subject fingerprint avoids treating windows as independent people.
            shift = {k: rng.lognormal(0,.12) for k in BANDS}
            for wi in range(windows_per_subject):
                x = simulate_window(label, cfg["channels"], rng, shift)
                feats = extract_features(x)
                rows.append({**feats, "dataset_id": "SYNTHETIC_REFERENCE_INFORMED", "subject_id": subject_id,
                    "participant_id": subject_id, "label": label, "recording_path": "SYNTHETIC_NOT_A_REAL_RECORDING",
                    "window_index": wi, "start_seconds": wi*WINDOW_SECONDS, "sampling_rate_hz": FS,
                    "n_eeg_channels": cfg["channels"], "qc_flag": bool(feats["qc_flat_channel_fraction"]>0 or feats["qc_high_amplitude_channel_fraction"]>.25)})
    return pd.DataFrame(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir', default='data/synthetic')
    p.add_argument('--subjects-per-class', type=int, default=72)
    p.add_argument('--windows-per-subject', type=int, default=3)
    p.add_argument('--seed', type=int, default=20261213)
    a=p.parse_args()
    if a.subjects_per_class < 10 or a.windows_per_subject < 1: raise SystemExit('Use >=10 synthetic participants/class and >=1 window/person.')
    out=Path(a.output_dir); out.mkdir(parents=True, exist_ok=True)
    manifest={"data_type":"synthetic","real_patient_data_used":False,"seed":a.seed,"sampling_rate_hz":FS,
      "window_seconds":WINDOW_SECONDS,"subjects_per_class":a.subjects_per_class,"windows_per_subject":a.windows_per_subject,
      "warning":"All class effects are illustrative simulator assumptions. No source EEG distributions were fitted. Metrics are synthetic-only and do not estimate clinical performance.","tasks":{}}
    for i,task in enumerate(TASKS):
        df=generate_task(task,a.subjects_per_class,a.windows_per_subject,a.seed+i)
        path=out/f'{task}_features.csv'; df.to_csv(path,index=False)
        manifest['tasks'][task]={"file":path.name,"windows":len(df),"participants":int(df.subject_id.nunique()),"classes":TASKS[task]['classes'],"channels":TASKS[task]['channels'],"source_reference_only":TASKS[task]['dataset_reference']}
        print(f'{task}: {len(df)} windows / {df.subject_id.nunique()} synthetic participants -> {path}')
    (out/'synthetic_data_manifest.json').write_text(json.dumps(manifest,indent=2))
    print('IMPORTANT: synthetic-only development data; not real patient evidence.')
if __name__=='__main__': main()
