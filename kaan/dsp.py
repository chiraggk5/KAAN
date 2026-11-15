"""Health-node feature extraction.

One 2-second acceleration capture goes in; a handful of numbers come out. Only
those numbers travel over LoRa (India's IN865 payload cap is 51 bytes at the
slowest data rate), so the raw signal never leaves the node.

The same routine is used by
  * simulation A (sims/sim_a_bearing.py), on both sensor models,
  * the plant twin's simulated health nodes, and
  * the C port in firmware/common/kaan_dsp.c, which is checked against this
    file by firmware/host_test.

Features
--------
vel_rms     broadband velocity, 10-1000 Hz, mm/s RMS  -> ISO 20816-3 zone
vel_1x/2x   velocity at 1x and 2x running speed        -> unbalance / misalignment
acc_rms, acc_peak, crest, kurtosis                     -> impulsiveness
hf_rms      acceleration RMS in the envelope band      -> early bearing wear
env_floor   median of the envelope spectrum
bpfo/bpfi/bsf/ftf   envelope-spectrum peak at each bearing defect frequency
                    (mean over harmonics), as a ratio to env_floor
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

G = 9.80665  # m/s^2 per g


@dataclass
class NodeConfig:
    """What the node is told at install time about the motor it sits on."""

    shaft_hz: float                      # rated running speed, rpm / 60
    orders: dict[str, float]             # bearing defect orders (kaan.bearing.orders_for)
    bandwidth_hz: float = 6300.0         # usable sensor bandwidth
    env_lo_frac: float = 0.25            # envelope band = [env_lo_frac, 1] x bandwidth
    speed_tol: float = 0.03              # search +-3 % around rated speed (slip)
    defect_tol: float = 0.02             # search +-2 % around each defect harmonic
    n_harm: int = 3
    vel_band: tuple[float, float] = (10.0, 1000.0)
    extra: dict = field(default_factory=dict)


def _line_amplitude(amp_spec: np.ndarray, k: int) -> float:
    """Amplitude of a spectral line from a Hann-windowed amplitude spectrum.

    Summing the power in the main lobe (+-2 bins) and dividing by the Hann
    equivalent noise bandwidth (1.5 bins) removes the scalloping loss.
    """
    lo = max(k - 2, 0)
    hi = min(k + 3, amp_spec.size)
    return float(np.sqrt(np.sum(amp_spec[lo:hi] ** 2) / 1.5))


def extract_features(acc_g: np.ndarray, fs: float, cfg: NodeConfig) -> dict[str, float]:
    x = np.asarray(acc_g, dtype=np.float64)
    x = x - x.mean()                       # remove gravity / DC offset
    n = x.size
    df = fs / n
    f = np.fft.rfftfreq(n, 1.0 / fs)
    X = np.fft.rfft(x)
    power = (X.real ** 2 + X.imag ** 2)

    # --- time-domain statistics -------------------------------------------
    ms = float(np.mean(x * x))
    acc_rms = float(np.sqrt(ms))
    acc_peak = float(np.max(np.abs(x)))
    crest = acc_peak / acc_rms if acc_rms > 0 else 0.0
    kurt = float(np.mean(x ** 4) / (ms * ms)) if ms > 0 else 0.0

    # --- velocity RMS, 10-1000 Hz (ISO 20816) ------------------------------
    v_lo, v_hi = cfg.vel_band
    v_hi = min(v_hi, cfg.bandwidth_hz)
    vb = (f >= v_lo) & (f <= v_hi)
    conv = (G * 1000.0) / (2.0 * np.pi * f[vb])        # g -> mm/s at each bin
    vel_rms = float(np.sqrt(2.0 * np.sum(power[vb] * conv * conv)) / n)

    # --- 1x and 2x running speed -------------------------------------------
    w = np.hanning(n)
    A = 2.0 * np.abs(np.fft.rfft(x * w)) / w.sum()      # amplitude spectrum, g peak
    k_lo = int(np.floor(cfg.shaft_hz * (1 - cfg.speed_tol) / df))
    k_hi = int(np.ceil(cfg.shaft_hz * (1 + cfg.speed_tol) / df)) + 1
    k_lo = max(k_lo, 1)
    k1 = k_lo + int(np.argmax(A[k_lo:k_hi]))
    shaft_est = cfg.shaft_hz
    # a real 1x line stands well clear of its neighbours just outside the search band
    nb = 0.5 * (A[max(k_lo - 8, 1)] + A[min(k_hi + 8, A.size - 1)])
    if A[k1] > 3.0 * nb and 1 <= k1 < A.size - 1:
        # parabolic interpolation on log-magnitude for sub-bin frequency
        a, b, c = np.log(A[k1 - 1] + 1e-30), np.log(A[k1] + 1e-30), np.log(A[k1 + 1] + 1e-30)
        den = a - 2 * b + c
        delta = 0.5 * (a - c) / den if abs(den) > 1e-12 else 0.0
        shaft_est = (k1 + float(np.clip(delta, -0.5, 0.5))) * df
    acc_1x = _line_amplitude(A, k1)
    k2c = int(round(2 * shaft_est / df))
    k2 = max(k2c - 2, 1) + int(np.argmax(A[max(k2c - 2, 1):k2c + 3]))
    acc_2x = _line_amplitude(A, k2)
    vel_1x = acc_1x * G * 1000.0 / (2 * np.pi * shaft_est) / np.sqrt(2.0)
    vel_2x = acc_2x * G * 1000.0 / (2 * np.pi * 2 * shaft_est) / np.sqrt(2.0)

    # --- envelope spectrum ---------------------------------------------------
    lo = cfg.env_lo_frac * cfg.bandwidth_hz
    hi = min(cfg.bandwidth_hz, 0.45 * fs)
    eb = (f >= lo) & (f <= hi)
    hf_rms = float(np.sqrt(2.0 * np.sum(power[eb])) / n)
    Z = np.zeros(n, dtype=np.complex128)
    Z[: X.size][eb] = 2.0 * X[eb]                       # analytic signal of the band
    env = np.abs(np.fft.ifft(Z))
    env = env - env.mean()
    E = 2.0 * np.abs(np.fft.rfft(env * w)) / w.sum()
    max_mod = hi - lo                                   # highest resolvable modulation frequency
    f_def_max = max(cfg.orders.values()) * shaft_est
    fb = (f >= 5.0) & (f <= min(max_mod, 3.6 * f_def_max))
    floor = float(np.median(E[fb])) if np.any(fb) else 0.0
    floor = max(floor, 1e-12)

    out = {
        "acc_rms": acc_rms, "acc_peak": acc_peak, "crest": crest, "kurtosis": kurt,
        "vel_rms": vel_rms, "vel_1x": float(vel_1x), "vel_2x": float(vel_2x),
        "shaft_hz": float(shaft_est), "hf_rms": hf_rms, "env_floor": floor,
    }
    for name, order in cfg.orders.items():
        f0 = order * shaft_est
        ratios = []
        for h in range(1, cfg.n_harm + 1):
            fh = h * f0
            if fh > 0.98 * max_mod:
                break
            half = max(cfg.defect_tol * fh, 1.5 * df)
            ka = max(int(np.floor((fh - half) / df)), 1)
            kb = min(int(np.ceil((fh + half) / df)) + 1, E.size)
            if kb > ka:
                ratios.append(float(np.max(E[ka:kb])) / floor)
        out[name] = float(np.mean(ratios)) if ratios else 0.0
    return out
