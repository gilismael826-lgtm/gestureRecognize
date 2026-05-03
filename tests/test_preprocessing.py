"""Test preprocessing: filter, standardization (Z-score), normalization (min-max)."""

import sys
sys.path.insert(0, 'src')

import numpy as np

from preprocessing.filter import EMGFilter
from preprocessing.normalization import MinMaxNormalizer
from preprocessing.standardization import SlidingStandardizer


def generate_sine(freq: float, fs: float, duration: float, n_channels: int = 8) -> np.ndarray:
    """Generate a sine wave at *freq* Hz for *duration* seconds, shape (n_samples, n_channels)."""
    n_samples = int(fs * duration)
    t = np.arange(n_samples, dtype=np.float32) / fs
    sine = np.sin(2 * np.pi * freq * t).astype(np.float32)
    return np.tile(sine[:, None], (1, n_channels))


# ---- filter ----

def test_filter_50hz_suppressed():
    fs = 500.0
    data = generate_sine(50.0, fs, 1.0)
    filt = EMGFilter(fs=fs)
    chunk = 50
    output = np.empty_like(data)
    for i in range(0, len(data), chunk):
        end = min(i + chunk, len(data))
        output[i:end] = filt.process(data[i:end])

    in_rms = np.sqrt(np.mean(data[-250:] ** 2))
    out_rms = np.sqrt(np.mean(output[-250:] ** 2))
    ratio = out_rms / in_rms if in_rms > 0 else 0
    assert ratio < 0.1, f"50 Hz suppression ratio {ratio:.4f} >= 0.1"
    print(f"[OK] test_filter_50hz_suppressed passed (ratio={ratio:.4f})")


def test_filter_100hz_passes():
    fs = 500.0
    data = generate_sine(100.0, fs, 1.0)
    filt = EMGFilter(fs=fs)
    chunk = 50
    output = np.empty_like(data)
    for i in range(0, len(data), chunk):
        end = min(i + chunk, len(data))
        output[i:end] = filt.process(data[i:end])

    in_rms = np.sqrt(np.mean(data[250:] ** 2))
    out_rms = np.sqrt(np.mean(output[250:] ** 2))
    ratio = out_rms / in_rms if in_rms > 0 else 0
    assert ratio > 0.5, f"100 Hz pass ratio {ratio:.4f} <= 0.5"
    print(f"[OK] test_filter_100hz_passes passed (ratio={ratio:.4f})")


def test_filter_state_continuity():
    fs = 500.0
    rng = np.random.RandomState(42)
    data = rng.randn(2000, 8).astype(np.float32) * 50.0

    ref_filt = EMGFilter(fs=fs)
    ref_out = ref_filt.process(data)

    seg_filt = EMGFilter(fs=fs)
    seg_out = np.empty_like(data)
    chunk = 100
    for i in range(0, len(data), chunk):
        end = min(i + chunk, len(data))
        seg_out[i:end] = seg_filt.process(data[i:end])

    diff = np.abs(ref_out[500:] - seg_out[500:])
    max_diff = float(np.max(diff))
    assert max_diff < 1e-4, f"Continuity max diff {max_diff:.6f} >= 1e-4"
    print(f"[OK] test_filter_state_continuity passed (max_diff={max_diff:.6f})")


def test_filter_reset():
    fs = 500.0
    data = generate_sine(80.0, fs, 0.5)
    filt = EMGFilter(fs=fs)
    out1 = filt.process(data)
    filt.reset()
    out2 = filt.process(data)
    assert np.allclose(out1, out2, atol=1e-6), "Reset should produce identical output"
    print("[OK] test_filter_reset passed")


# ---- Z-score standardization ----

def test_zscore_convergence():
    rng = np.random.RandomState(123)
    data = rng.randn(5000, 8).astype(np.float32) * 20.0 + 200.0

    stdizer = SlidingStandardizer(n_channels=8, alpha=0.001)
    output = stdizer.process(data)

    tail_mean = np.mean(output[2000:])
    assert abs(tail_mean) < 0.5, f"Tail mean {tail_mean:.4f} >= 0.5"
    print(f"[OK] test_zscore_convergence passed (tail_mean={tail_mean:.4f})")


def test_zscore_adaptation():
    rng = np.random.RandomState(42)
    n = 5000
    baseline = np.linspace(200, 400, n).astype(np.float32)
    data = rng.randn(n, 8).astype(np.float32) * 5.0 + baseline[:, None]

    stdizer = SlidingStandardizer(n_channels=8, alpha=0.001)
    output = stdizer.process(data)

    late_mean = np.mean(output[3000:])
    assert abs(late_mean) < 1.0, f"Late mean {late_mean:.4f} >= 1.0"
    print(f"[OK] test_zscore_adaptation passed (late_mean={late_mean:.4f})")


def test_zscore_reset():
    rng = np.random.RandomState(99)
    data = rng.randn(500, 8).astype(np.float32) * 30.0 + 150.0

    stdizer = SlidingStandardizer(alpha=0.001)
    out1 = stdizer.process(data)
    stdizer.reset()
    out2 = stdizer.process(data)
    assert np.allclose(out1, out2, atol=1e-6), "Reset should produce identical output"
    print("[OK] test_zscore_reset passed")


# ---- min-max normalization ----

def test_minmax_bounds():
    """Min-max output converges toward [-1, 1] as range is discovered."""
    rng = np.random.RandomState(42)
    data = rng.randn(10000, 8).astype(np.float32) * 100.0 + 300.0

    norm = MinMaxNormalizer(n_channels=8, alpha=0.01)
    output = norm.process(data)

    late = output[5000:]  # after full warm-up
    late_min = float(np.min(late))
    late_max = float(np.max(late))
    assert late_min >= -2.5, f"Late min {late_min:.4f} < -2.5"
    assert late_max <= 2.5, f"Late max {late_max:.4f} > 2.5"
    # Centre of data should be roughly 0 (300 in range ~200-400)
    center = float(np.median(late))
    assert -0.3 < center < 0.3, f"Center {center:.4f} not near 0"
    print(f"[OK] test_minmax_bounds passed (range=[{late_min:.4f}, {late_max:.4f}], center={center:.4f})")


def test_minmax_range_expands():
    """Range should grow as new extreme values arrive."""
    norm = MinMaxNormalizer(n_channels=1, alpha=0.01)
    # Feed increasing values
    out1 = norm.process(np.array([[50.0]]))
    out2 = norm.process(np.array([[100.0]]))
    assert out1[0, 0] < out2[0, 0], "Scaling should expand with larger values"
    print(f"[OK] test_minmax_range_expands passed (out1={out1[0,0]:.4f}, out2={out2[0,0]:.4f})")


def test_minmax_reset():
    rng = np.random.RandomState(99)
    data = rng.randn(500, 8).astype(np.float32) * 30.0 + 150.0

    norm = MinMaxNormalizer(alpha=0.01)
    out1 = norm.process(data)
    norm.reset()
    out2 = norm.process(data)
    assert np.allclose(out1, out2, atol=1e-6), "Reset should produce identical output"
    print("[OK] test_minmax_reset passed")


# ---- edge cases ----

def test_empty_input():
    filt = EMGFilter()
    out = filt.process(np.empty((0, 8), dtype=np.float32))
    assert out.shape == (0, 8)

    stdizer = SlidingStandardizer()
    out = stdizer.process(np.empty((0, 8), dtype=np.float32))
    assert out.shape == (0, 8)

    norm = MinMaxNormalizer()
    out = norm.process(np.empty((0, 8), dtype=np.float32))
    assert out.shape == (0, 8)
    print("[OK] test_empty_input passed")


if __name__ == '__main__':
    test_filter_50hz_suppressed()
    test_filter_100hz_passes()
    test_filter_state_continuity()
    test_filter_reset()
    test_zscore_convergence()
    test_zscore_adaptation()
    test_zscore_reset()
    test_minmax_bounds()
    test_minmax_range_expands()
    test_minmax_reset()
    test_empty_input()
    print("\nAll preprocessing tests passed.")
