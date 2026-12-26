"""What the predictor is allowed to see: an Observation of noisy sensor readings.

Hidden worm variables (hunger, sensitivity, territory, true position) are NOT here.
Everything below is derived only from noisy readings, the static map, and past sightings.

Why the temporal features matter: a single noisy reading can't tell a passing convoy from
a thumper that has pounded for 10 seconds, but worms only commit to SUSTAINED vibration
(and only once hungry). Averages over time remove the noise; "loud_ticks" says how long a
spot has been loud; "quiet_ticks" (time since a worm last surfaced nearby) is a proxy for
the hidden hunger, which resets when a worm feeds. "vib_peak" marks the loudest spot
nearby, because a hunting worm surfaces at the loudest point it can hear.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import maximum_filter

FEATURE_NAMES = [
    "vibration",
    "vib_mean5",
    "vib_mean20",
    "vib_trend",
    "vib_nbr_max",
    "vib_peak",
    "loud_ticks",
    "sand_depth",
    "spice",
    "sighting_recency",
    "quiet_ticks",
]

LOUD_LEVEL = 0.3  # smoothed reading above this counts as "loud"
LOUD_CAP = 60  # ticks; loud_ticks is reported as min(count, cap) / cap
NEIGHBOURHOOD = 9  # tiles; a worm that hears something within ~4 tiles may surface there


@dataclass
class Observation:
    vibration: np.ndarray  # noisy seismic reading this tick, (H, W)
    sand_depth: np.ndarray
    spice: np.ndarray
    sighting_recency: np.ndarray  # 1 = a worm surfaced right here just now, 0 = never/long ago
    rock: np.ndarray  # bool; worms cannot surface on rock
    vib_mean5: np.ndarray | None = None
    vib_mean20: np.ndarray | None = None
    vib_trend: np.ndarray | None = None
    vib_nbr_max: np.ndarray | None = None
    vib_peak: np.ndarray | None = None  # ~1 at the loudest spot in the neighbourhood
    loud_ticks: np.ndarray | None = None
    quiet_ticks: np.ndarray | None = None  # 0 = a worm surfaced nearby just now, 1 = not for a long time

    def __post_init__(self) -> None:
        # Without history (e.g. a single reading) temporal features fall back to "now".
        for name in ("vib_mean5", "vib_mean20", "vib_nbr_max"):
            if getattr(self, name) is None:
                setattr(self, name, self.vibration)
        if self.vib_peak is None:
            self.vib_peak = self.vib_mean5 / (self.vib_nbr_max + 0.02)
        if self.vib_trend is None:
            self.vib_trend = np.zeros_like(self.vibration)
        if self.loud_ticks is None:
            self.loud_ticks = np.zeros_like(self.vibration)
        if self.quiet_ticks is None:
            self.quiet_ticks = np.ones_like(self.vibration)

    def features(self) -> np.ndarray:
        """(H*W, n_features) matrix, row-major tiles."""
        return np.stack([np.asarray(getattr(self, name), dtype=float).ravel() for name in FEATURE_NAMES], axis=1)


class SensorMemory:
    """Rolling memory of past noisy readings, kept by the sensing side (not the worms)."""

    def __init__(self, shape: tuple[int, int], window: int = 20):
        self.buffer: deque[np.ndarray] = deque(maxlen=window)
        self.loud = np.zeros(shape)
        self._loud_before = np.zeros(shape)
        self.last_tick: int | None = None

    def record(self, tick: int, reading: np.ndarray) -> dict[str, np.ndarray]:
        """Store this tick's reading (re-reading within the same tick replaces it)."""
        if tick == self.last_tick and self.buffer:
            self.buffer[-1] = reading
        else:
            self.buffer.append(reading)
            self._loud_before = self.loud
            self.last_tick = tick
        history = np.stack(self.buffer)
        mean5 = history[-5:].mean(axis=0)
        mean20 = history.mean(axis=0)
        self.loud = np.where(mean5 > LOUD_LEVEL, self._loud_before + 1, 0)
        nbr_max = maximum_filter(mean5, size=NEIGHBOURHOOD, mode="constant")
        return {
            "vib_mean5": mean5,
            "vib_mean20": mean20,
            "vib_trend": mean5 - mean20,
            "vib_nbr_max": nbr_max,
            # Worms surface at the loudest spot they hear, so "am I the local peak?" matters.
            "vib_peak": mean5 / (nbr_max + 0.02),
            "loud_ticks": np.minimum(self.loud, LOUD_CAP) / LOUD_CAP,
        }
