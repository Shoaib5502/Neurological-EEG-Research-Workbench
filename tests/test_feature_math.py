import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import numpy as np
from extract_features import feature_window

def test_feature_window_finite():
 sf=128;t=np.arange(sf*4)/sf;x=np.vstack([np.sin(2*np.pi*10*t),np.sin(2*np.pi*6*t)])
 f=feature_window(x,sf)
 assert 'alpha_relative_power_median' in f
 assert all(np.isfinite(v) for v in f.values())
 assert 'qc_flat_channel_fraction' in f

def test_feature_window_flags_flat_channel():
 x=np.vstack([np.zeros(512),np.sin(np.arange(512)/10)])
 f=feature_window(x,128)
 assert f['qc_flat_channel_fraction']>0
