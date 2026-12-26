"""Fractal Perlin noise in pure numpy (no C extension, so it installs anywhere)."""

from __future__ import annotations

import numpy as np


def _fade(t: np.ndarray) -> np.ndarray:
    return t * t * t * (t * (t * 6 - 15) + 10)


def _perlin_layer(width: int, height: int, cell: float, rng: np.random.Generator) -> np.ndarray:
    gx = int(np.ceil(width / cell)) + 2
    gy = int(np.ceil(height / cell)) + 2
    angles = rng.uniform(0, 2 * np.pi, (gy, gx))
    grad_x, grad_y = np.cos(angles), np.sin(angles)

    ys, xs = np.mgrid[0:height, 0:width]
    fx, fy = xs / cell, ys / cell
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0

    def corner(ix: np.ndarray, iy: np.ndarray, dx: np.ndarray, dy: np.ndarray) -> np.ndarray:
        return grad_x[iy, ix] * dx + grad_y[iy, ix] * dy

    n00 = corner(x0, y0, tx, ty)
    n10 = corner(x0 + 1, y0, tx - 1, ty)
    n01 = corner(x0, y0 + 1, tx, ty - 1)
    n11 = corner(x0 + 1, y0 + 1, tx - 1, ty - 1)
    u, v = _fade(tx), _fade(ty)
    top = n00 + u * (n10 - n00)
    bottom = n01 + u * (n11 - n01)
    return top + v * (bottom - top)


def perlin(width: int, height: int, scale: float, seed: int, octaves: int = 4, persistence: float = 0.5) -> np.ndarray:
    """Return a (height, width) array of fractal Perlin noise normalised to 0..1."""
    rng = np.random.default_rng(seed)
    total = np.zeros((height, width))
    amplitude, frequency = 1.0, 1.0
    for _ in range(octaves):
        total += amplitude * _perlin_layer(width, height, scale / frequency, rng)
        amplitude *= persistence
        frequency *= 2
    lo, hi = total.min(), total.max()
    return (total - lo) / (hi - lo + 1e-12)
