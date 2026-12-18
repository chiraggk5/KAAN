"""How the electrician actually wired the panel nodes, mistakes included.

The twin produces each motor's true kW and PF. A real panel node does not see "motor W1": it sees
input 3, carrying whatever cable was clipped there, measured against whichever phase the voltage tap
is on. This turns true motor power into the per-input readings the firmware sends (signed W and var,
signed PF, volts, amps), so install-day mistakes can be seeded in the demo and caught by
kaan.gateway.commission exactly as they would be on site.
"""
from __future__ import annotations

import numpy as np

from ..site import Site, panel_channels


class Wiring:
    def __init__(self, site: Site, seed: int = 1):
        self.site = site
        chans = panel_channels(site)
        self.keys = list(chans)
        idx = site.asset_index()
        self.asset = np.array([idx[chans[k]] for k in self.keys])
        self.shift = np.zeros(len(self.keys))                  # degrees added to the true angle
        rng = np.random.default_rng([seed, 21])
        panels = sorted({k[0] for k in self.keys})
        pv = {p: 229.0 + rng.normal(0, 2.0) for p in panels}
        self.v = np.array([pv[k[0]] for k in self.keys])
        self.no_voltage: set[str] = set()

    def _at(self, asset_id: str) -> int:
        a = self.site.asset_index()[asset_id]
        return int(np.flatnonzero(self.asset == a)[0])

    # install-day mistakes ------------------------------------------------
    def reverse(self, asset_id: str) -> None:
        self.shift[self._at(asset_id)] += 180.0

    def wrong_phase(self, asset_id: str) -> None:
        self.shift[self._at(asset_id)] += 120.0

    def swap(self, a: str, b: str) -> None:
        i, j = self._at(a), self._at(b)
        self.asset[i], self.asset[j] = self.asset[j], self.asset[i]

    def reset(self) -> None:
        """The electrician turns the CTs round and moves them to the right phase. Swapped cables stay
        where they are: those are fixed on the gateway, by re-assigning the inputs."""
        self.shift[:] = 0.0
        self.no_voltage.clear()

    # what the node measures ------------------------------------------------
    def read(self, kw_row: np.ndarray, pf_row: np.ndarray) -> list[tuple]:
        kw = np.asarray(kw_row, dtype=float)[self.asset]
        pf = np.clip(np.asarray(pf_row, dtype=float)[self.asset], 0.05, 1.0)
        on = kw > 0
        s = np.where(on, kw * 1000.0 / 3.0 / pf, 0.0)          # VA on the metered phase
        ang = np.arccos(pf) + np.radians(self.shift)
        v = self.v.copy()
        dead = np.array([k[0] in self.no_voltage for k in self.keys])
        amps = s / v
        w, q = s * np.cos(ang), s * np.sin(ang)
        pfm = np.where(on, np.cos(ang), 0.0)
        if dead.any():
            w, q, pfm, v = np.where(dead, 0, w), np.where(dead, 0, q), np.where(dead, 0, pfm), np.where(dead, 0.4, v)
        return [(k[0], k[1], float(w[i]), float(q[i]), float(pfm[i]), float(v[i]), float(amps[i]))
                for i, k in enumerate(self.keys)]
