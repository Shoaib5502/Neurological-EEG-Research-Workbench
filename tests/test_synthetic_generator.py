import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import numpy as np
from generate_synthetic_data import FS, TASKS, extract_features, simulate_window

def test_synthetic_window_shape_and_finite_features():
    rng=np.random.default_rng(123)
    shift={k:1.0 for k in ('delta','theta','alpha','beta','gamma')}
    x=simulate_window('Healthy', TASKS['dementia-3class']['channels'], rng, shift)
    assert x.shape==(19,FS*4)
    f=extract_features(x)
    assert len(f)>=20
    assert all(np.isfinite(v) for v in f.values())

def test_generator_task_labels_are_separate():
    assert TASKS['dementia-3class']['classes']==['Healthy',"Alzheimer's",'FTD']
    assert TASKS['pd-vs-healthy']['classes']==['Healthy',"Parkinson's"]
    assert TASKS['chbmit-seizure']['classes']==['Non-ictal','Ictal']
