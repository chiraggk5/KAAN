"""Synthetic machine vibration and accelerometer sensor models.

Vibration model (after Randall & Antoni's bearing model): a localised race
fault produces one impact every 1/BPFO seconds, with ~1 % random slip between
impacts; each impact rings a structural resonance somewhere between 2 and
5 kHz. That is added to an ordinary machine background: 1x and 2x running
speed, 100 Hz electromagnetic hum and broadband noise (about 0.04 g RMS total).

Sensor model: an ideal anti-alias filter at the datasheet bandwidth, resampling
to the datasheet output rate, datasheet noise density, and 16-bit quantisation.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import fftconvolve

from .dsp import G

# Datasheet figures: ST IIS3DWB (DS12569) and InvenSense MPU-6050 (PS-MPU-6000A).
SENSORS: dict[str, dict] = {
    "IIS3DWB": {"odr": 26667.0, "bw": 6300.0, "noise_density": 75e-6, "range_g": 8.0, "bits": 16},
    "MPU6050": {"odr": 1000.0, "bw": 260.0, "noise_density": 400e-6, "range_g": 8.0, "bits": 16},
}


@dataclass
class MachineVib:
    shaft_hz: float = 1480.0 / 60.0      # rated speed
    v1x_mm_s: float = 1.0                # RMS velocity at 1x (residual unbalance)
    v2x_mm_s: float = 0.4                # RMS velocity at 2x (alignment)
    em_g: float = 0.010                  # RMS acceleration at 100 Hz (2x line frequency)
    noise_g: float = 0.030               # RMS broadband machine noise, 0-noise_bw
    noise_bw: float = 10000.0
    bearing_amp_g: float = 0.0           # peak of each bearing impact, g (0 = healthy)
    bearing_order: float = 3.585         # impacts per shaft revolution (BPFO of a 6205)
    bearing_kind: str = "outer"          # 'outer' or 'inner' (inner is modulated at 1x)
    res_hz: float | None = None          # resonance; drawn in 2-5 kHz if None
    zeta: float = 0.04                   # damping ratio of the resonance
    slip_jitter: float = 0.01


def synth(rng: np.random.Generator, fs: float, dur: float, m: MachineVib) -> np.ndarray:
    """Return a 'true' acceleration signal in g, sampled at fs."""
    n = int(round(fs * dur))
    t = np.arange(n) / fs
    # actual speed sits between rated speed and synchronous speed (lighter load)
    shaft = m.shaft_hz * (1.0 + rng.uniform(0.0, 0.010))
    x = np.zeros(n)
    for mult, v in ((1.0, m.v1x_mm_s), (2.0, m.v2x_mm_s)):
        if v > 0:
            fq = mult * shaft
            amp_g = v * np.sqrt(2.0) * 1e-3 * 2 * np.pi * fq / G
            x += amp_g * np.sin(2 * np.pi * fq * t + rng.uniform(0, 2 * np.pi))
    if m.em_g > 0:
        x += m.em_g * np.sqrt(2.0) * np.sin(2 * np.pi * 100.0 * t + rng.uniform(0, 2 * np.pi))
    if m.noise_g > 0:
        # band-limited Gaussian noise synthesised in the frequency domain
        nf = n // 2 + 1
        f = np.fft.rfftfreq(n, 1.0 / fs)
        band = (f > 0) & (f <= m.noise_bw)
        k = int(band.sum())
        spec = np.zeros(nf, dtype=np.complex128)
        s = m.noise_g * n / (2.0 * np.sqrt(k))
        spec[band] = s * (rng.standard_normal(k) + 1j * rng.standard_normal(k))
        x += np.fft.irfft(spec, n)
    if m.bearing_amp_g > 0:
        x += _bearing_impacts(rng, fs, n, shaft, m)
    return x


def _bearing_impacts(rng, fs, n, shaft, m: MachineVib) -> np.ndarray:
    period = 1.0 / (m.bearing_order * shaft)
    n_imp = int(n / fs / period) + 3
    gaps = period * (1.0 + m.slip_jitter * rng.standard_normal(n_imp))
    times = np.cumsum(gaps) - rng.uniform(0, period)
    times = times[(times >= 0) & (times < n / fs)]
    amps = m.bearing_amp_g * (1.0 + 0.1 * rng.standard_normal(times.size))
    if m.bearing_kind == "inner":
        # the fault rotates through the load zone once per revolution
        amps = amps * 0.5 * (1.0 + np.cos(2 * np.pi * shaft * times))
    train = np.zeros(n)
    np.add.at(train, np.minimum((times * fs).astype(int), n - 1), amps)
    f_res = m.res_hz if m.res_hz else rng.uniform(2000.0, 5000.0)
    tau = 1.0 / (2 * np.pi * f_res * m.zeta)
    tk = np.arange(int(8 * tau * fs) + 1) / fs
    kernel = np.exp(-tk / tau) * np.sin(2 * np.pi * f_res * tk)
    return fftconvolve(train, kernel)[:n]


def sense(rng: np.random.Generator, x_true: np.ndarray, fs_true: float, sensor: str | dict) -> tuple[np.ndarray, float]:
    """Pass a true acceleration signal through a sensor model.

    Returns (samples in g at the sensor's output rate, output rate).
    """
    s = SENSORS[sensor] if isinstance(sensor, str) else sensor
    n = x_true.size
    dur = n / fs_true
    m = int(round(dur * s["odr"]))
    X = np.fft.rfft(x_true)
    f = np.fft.rfftfreq(n, 1.0 / fs_true)
    X[f > s["bw"]] = 0.0                                # ideal anti-alias filter
    mf = m // 2 + 1
    Y = np.zeros(mf, dtype=np.complex128)
    k = min(mf, X.size)
    Y[:k] = X[:k] * (m / n)                             # FFT resampling
    # sensor self-noise, white inside the sensor bandwidth
    fy = np.fft.rfftfreq(m, 1.0 / s["odr"])
    band = (fy > 0) & (fy <= s["bw"])
    kb = int(band.sum())
    sigma = s["noise_density"] * np.sqrt(s["bw"])
    Y[band] += sigma * m / (2.0 * np.sqrt(kb)) * (rng.standard_normal(kb) + 1j * rng.standard_normal(kb))
    y = np.fft.irfft(Y, m)
    lsb = 2.0 * s["range_g"] / (2 ** s["bits"])
    y = np.clip(np.round(y / lsb) * lsb, -s["range_g"], s["range_g"] - lsb)
    return y, float(s["odr"])
