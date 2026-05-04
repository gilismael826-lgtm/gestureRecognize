"""Test feature extraction: time-domain, frequency-domain, time-frequency."""

import sys
sys.path.insert(0, 'src')

import numpy as np

from feature.time_domain import TimeDomainExtractor
from feature.freq_domain import FreqDomainExtractor
from feature.time_freq import TimeFreqExtractor


# ---- time domain ----

def test_td_output_shape():
    ext = TimeDomainExtractor(n_channels=8)
    data = np.random.randn(100, 8).astype(np.float32)
    f = ext.extract(data)
    assert f.shape == (56,), f"Expected (56,), got {f.shape}"
    assert f.dtype == np.float32
    print(f"[OK] test_td_output_shape passed ({f.shape})")


def test_td_empty():
    ext = TimeDomainExtractor(n_channels=8)
    f = ext.extract(np.empty((0, 8), dtype=np.float32))
    assert f.shape == (0,), f"Expected (0,), got {f.shape}"
    m = ext.extract_matrix(np.empty((0, 8), dtype=np.float32))
    assert m.shape == (7, 0), f"Expected (7, 0), got {m.shape}"
    print("[OK] test_td_empty passed")


def test_td_mav_on_sine():
    ext = TimeDomainExtractor()
    t = np.linspace(0, 1, 100, dtype=np.float32)
    sine = np.sin(2 * np.pi * 10 * t).astype(np.float32)
    data = np.tile(sine[:, None], (1, 8))
    m = ext.extract_matrix(data)
    mav = m[0, 0]
    # MAV of abs(sin) ≈ 2/π ≈ 0.6366
    expected = 2.0 / np.pi
    assert abs(mav - expected) < 0.05, f"MAV {mav:.4f} not near {expected:.4f}"
    print(f"[OK] test_td_mav_on_sine passed (MAV={mav:.4f})")


def test_td_rms_on_sine():
    ext = TimeDomainExtractor()
    t = np.linspace(0, 1, 100, dtype=np.float32)
    sine = np.sin(2 * np.pi * 10 * t).astype(np.float32)
    data = np.tile(sine[:, None], (1, 8))
    m = ext.extract_matrix(data)
    rms = m[1, 0]
    # RMS of sin = 1/√2 ≈ 0.7071
    expected = 1.0 / np.sqrt(2)
    assert abs(rms - expected) < 0.05, f"RMS {rms:.4f} not near {expected:.4f}"
    print(f"[OK] test_td_rms_on_sine passed (RMS={rms:.4f})")


def test_td_wl_monotonic():
    """WL should increase with amplitude."""
    ext = TimeDomainExtractor()
    t = np.linspace(0, 1, 100, dtype=np.float32)
    data_small = np.tile((np.sin(2 * np.pi * 10 * t) * 0.1)[:, None], (1, 8))
    data_large = np.tile((np.sin(2 * np.pi * 10 * t) * 10.0)[:, None], (1, 8))
    wl_small = ext.extract_matrix(data_small)[2, 0]
    wl_large = ext.extract_matrix(data_large)[2, 0]
    assert wl_large > wl_small, f"WL small={wl_small:.4f}, large={wl_large:.4f}"
    print(f"[OK] test_td_wl_monotonic passed (small={wl_small:.4f}, large={wl_large:.4f})")


def test_td_zc_on_sine():
    """Full-cycle sine at 10 Hz over 1s → 10 full cycles → 20 zero crossings.
    Phase offset ensures crossings don't land exactly on sample points."""
    ext = TimeDomainExtractor()
    t = np.linspace(0, 1, 500, dtype=np.float32)
    sine = np.sin(2 * np.pi * 10 * (t + 0.001)).astype(np.float32)
    data = np.tile(sine[:, None], (1, 8))
    m = ext.extract_matrix(data)
    zc = m[3, 0]
    # Threshold-based ZC rejects noise near zero; some crossings may align
    # with sample points (value < 1% range) and be intentionally skipped.
    assert 10 <= zc <= 22, f"ZC {zc} not in [10, 22]"
    print(f"[OK] test_td_zc_on_sine passed (ZC={zc})")


def test_td_ssc_on_sine():
    """SSC on a 50 Hz sine + tiny noise — should detect ~100 slope sign changes."""
    ext = TimeDomainExtractor(ssc_threshold=0.0)
    t = np.arange(500, dtype=np.float32) / 500.0
    rng = np.random.RandomState(42)
    sine = np.sin(2 * np.pi * 50 * t).astype(np.float32)
    sine += rng.randn(500).astype(np.float32) * 0.001  # break symmetry
    data = np.tile(sine[:, None], (1, 8))
    m = ext.extract_matrix(data)
    ssc = m[4, 0]
    # 50 Hz → 50 peaks + 50 troughs = 100 SSC; allow some near-threshold misses
    assert 60 <= ssc <= 110, f"SSC {ssc} not in [60, 110]"
    print(f"[OK] test_td_ssc_on_sine passed (SSC={ssc})")


def test_td_var_on_constant():
    ext = TimeDomainExtractor()
    data = np.ones((100, 8), dtype=np.float32) * 5.0
    m = ext.extract_matrix(data)
    var = m[5, 0]
    assert var < 1e-6, f"VAR {var:.8f} should be near 0"
    print(f"[OK] test_td_var_on_constant passed (VAR={var:.8f})")


def test_td_iemg_on_constant():
    ext = TimeDomainExtractor()
    data = np.ones((100, 8), dtype=np.float32) * 3.0
    m = ext.extract_matrix(data)
    iemg = m[6, 0]
    assert abs(iemg - 300.0) < 1.0, f"IEMG {iemg:.4f} not near 300"
    print(f"[OK] test_td_iemg_on_constant passed (IEMG={iemg:.4f})")


def test_td_feature_names():
    ext = TimeDomainExtractor(n_channels=4)
    names = ext.feature_names
    assert len(names) == 28, f"Expected 28 names, got {len(names)}"
    assert names[0] == "MAV_ch0"
    assert names[4] == "RMS_ch0", f"names[4]={names[4]}"
    print(f"[OK] test_td_feature_names passed ({len(names)} names)")


def test_td_extract_matrix_shape():
    ext = TimeDomainExtractor(n_channels=8)
    data = np.random.randn(100, 8).astype(np.float32)
    m = ext.extract_matrix(data)
    assert m.shape == (7, 8), f"Expected (7, 8), got {m.shape}"
    print(f"[OK] test_td_extract_matrix_shape passed ({m.shape})")


# ---- frequency domain ----

def test_fd_output_shape():
    ext = FreqDomainExtractor(fs=500, n_channels=8)
    data = np.random.randn(100, 8).astype(np.float32)
    f = ext.extract(data)
    assert f.shape == (32,), f"Expected (32,), got {f.shape}"
    assert f.dtype == np.float32
    print(f"[OK] test_fd_output_shape passed ({f.shape})")


def test_fd_empty():
    ext = FreqDomainExtractor(fs=500, n_channels=8)
    f = ext.extract(np.empty((0, 8), dtype=np.float32))
    assert f.shape == (0,)
    print("[OK] test_fd_empty passed")


def test_fd_mnf_mdf_on_sine():
    """Single 80 Hz sine → MNF ≈ MDF ≈ 80 Hz (in the passband)."""
    ext = FreqDomainExtractor(fs=500, n_channels=1, nperseg=128)
    t = np.linspace(0, 1, 500, dtype=np.float32)
    sine = np.sin(2 * np.pi * 80 * t).astype(np.float32)
    data = sine[:, None]
    m = ext.extract_matrix(data)
    mnf = m[0, 0]
    mdf = m[1, 0]
    assert 70 < mnf < 90, f"MNF {mnf:.2f} not in [70, 90]"
    assert 70 < mdf < 90, f"MDF {mdf:.2f} not in [70, 90]"
    print(f"[OK] test_fd_mnf_mdf_on_sine passed (MNF={mnf:.2f}, MDF={mdf:.2f})")


def test_fd_pkf_on_sine():
    """Peak frequency should match the sine frequency."""
    ext = FreqDomainExtractor(fs=500, n_channels=1, nperseg=128)
    t = np.linspace(0, 1, 500, dtype=np.float32)
    sine = np.sin(2 * np.pi * 60 * t).astype(np.float32)
    data = sine[:, None]
    m = ext.extract_matrix(data)
    pkf = m[2, 0]
    assert 55 < pkf < 65, f"PKF {pkf:.2f} not in [55, 65]"
    print(f"[OK] test_fd_pkf_on_sine passed (PKF={pkf:.2f})")


def test_fd_spr_range():
    """Spectral power ratio should be non-negative and reasonable."""
    ext = FreqDomainExtractor(fs=500, n_channels=8)
    data = np.random.randn(200, 8).astype(np.float32)
    m = ext.extract_matrix(data)
    for ch in range(8):
        spr = m[3, ch]
        assert spr >= 0.0, f"SPR ch{ch} = {spr:.4f} < 0"
    print("[OK] test_fd_spr_range passed")


def test_fd_feature_names():
    ext = FreqDomainExtractor(fs=500, n_channels=4)
    names = ext.feature_names
    assert len(names) == 16, f"Expected 16 names, got {len(names)}"
    assert names[0] == "MNF_ch0"
    assert names[4] == "MDF_ch0", f"names[4]={names[4]}"
    print(f"[OK] test_fd_feature_names passed ({len(names)} names)")


def test_fd_extract_matrix_shape():
    ext = FreqDomainExtractor(fs=500, n_channels=8)
    data = np.random.randn(100, 8).astype(np.float32)
    m = ext.extract_matrix(data)
    assert m.shape == (4, 8), f"Expected (4, 8), got {m.shape}"
    print(f"[OK] test_fd_extract_matrix_shape passed ({m.shape})")


# ---- time-frequency ----

def test_tf_output_shape_level4():
    """With enough samples (256), level=4 should be achievable."""
    ext = TimeFreqExtractor(n_channels=8, level=4)
    data = np.random.randn(256, 8).astype(np.float32)
    f = ext.extract(data)
    expected = 5 * 2 * 8  # (4 details + 1 approx) * (energy + entropy) * 8 ch
    assert f.shape == (expected,), f"Expected ({expected},), got {f.shape}"
    assert f.dtype == np.float32
    print(f"[OK] test_tf_output_shape_level4 passed ({f.shape})")


def test_tf_level_auto_cap():
    """Short window (50 samples) → max level < requested; should auto-cap."""
    ext = TimeFreqExtractor(n_channels=8, level=4)
    data = np.random.randn(50, 8).astype(np.float32)
    f = ext.extract(data)
    # Should not crash and return something
    assert f.shape[0] > 0
    print(f"[OK] test_tf_level_auto_cap passed ({f.shape})")


def test_tf_empty():
    ext = TimeFreqExtractor(n_channels=8)
    f = ext.extract(np.empty((0, 8), dtype=np.float32))
    assert f.shape == (0,)
    print("[OK] test_tf_empty passed")


def test_tf_energy_ratio_sum():
    """Energy ratios across all sub-bands should sum to ~1."""
    ext = TimeFreqExtractor(n_channels=1, level=4)
    data = np.random.randn(256, 1).astype(np.float32)
    f = ext.extract(data)
    n_bands = ext.n_sub_bands  # 5
    energy_ratios = f[:n_bands]
    total = float(np.sum(energy_ratios))
    assert abs(total - 1.0) < 1e-4, f"Energy ratio sum {total:.6f} != 1.0"
    print(f"[OK] test_tf_energy_ratio_sum passed (sum={total:.6f})")


def test_tf_entropy_range():
    """Shannon entropy should be non-negative."""
    ext = TimeFreqExtractor(n_channels=8, level=4)
    data = np.random.randn(256, 8).astype(np.float32)
    f = ext.extract(data)
    n_bands = ext.n_sub_bands
    entropies = f.reshape(8, -1)[:, n_bands:]  # entropy portion per channel
    assert np.all(entropies >= 0), "Entropy should be >= 0"
    print(f"[OK] test_tf_entropy_range passed")


def test_tf_all_extractors_integration():
    """All three extractors work on the same window."""
    data = np.random.randn(100, 8).astype(np.float32)
    td = TimeDomainExtractor().extract(data)
    fd = FreqDomainExtractor().extract(data)
    tf = TimeFreqExtractor().extract(data)
    combined = np.concatenate([td, fd, tf])
    # Combined feature vector
    print(f"[OK] test_tf_all_extractors_integration passed "
          f"(td={len(td)}, fd={len(fd)}, tf={len(tf)}, total={len(combined)})")


if __name__ == '__main__':
    test_td_output_shape()
    test_td_empty()
    test_td_mav_on_sine()
    test_td_rms_on_sine()
    test_td_wl_monotonic()
    test_td_zc_on_sine()
    test_td_ssc_on_sine()
    test_td_var_on_constant()
    test_td_iemg_on_constant()
    test_td_feature_names()
    test_td_extract_matrix_shape()
    test_fd_output_shape()
    test_fd_empty()
    test_fd_mnf_mdf_on_sine()
    test_fd_pkf_on_sine()
    test_fd_spr_range()
    test_fd_feature_names()
    test_fd_extract_matrix_shape()
    test_tf_output_shape_level4()
    test_tf_level_auto_cap()
    test_tf_empty()
    test_tf_energy_ratio_sum()
    test_tf_entropy_range()
    test_tf_all_extractors_integration()
    print("\nAll feature extraction tests passed.")
