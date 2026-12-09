#!/usr/bin/env python3
"""
Fig 1, nadir-relative: slant dust optical depth tau vs off-nadir angle and starting height
at the reference point 50N 188E, for the annual and diurnal mean MCD field.

Profile: beta(z) from the 3D mean field, PCHIP-interpolated in log(beta)
(lat, lon, z) to the point, on a 1 m height grid; beta is held constant below
the lowest MCD level (~4.5 m).

Angle: off-nadir theta_n, 0 = pointing straight down, 90 = horizontal
(theta_n = 90 - angle below horizontal, so sin and cos swap).

Path: a straight ray leaving height z0 at theta_n over a spherical Mars
(R = 3389.5 km). Its closest approach to Mars' centre is b = (R+z0) sin theta_n, so

    tau(theta_n, z0) = int_0^z0 beta(h) (R+h) / sqrt((R+h)^2 - (R+z0)^2 sin^2 theta_n) dh

which reduces to tau_vertical / cos(theta_n) for a flat planet. Angles 0-88 deg
(from 1300 m the ray reaches the ground only below 88.41 deg off nadir),
starting heights 25-1300 m.

Input : ../data/bext_arcadia.nc   (step 02 of the package)
Output: figures/fig1_tau_nadir_altitude.png, figures/fig1_tau_nadir_altitude.csv
"""
import argparse
import os

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from scipy.interpolate import RegularGridInterpolator

matplotlib.use("Agg")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "data", "bext_arcadia.nc")
R_MARS = 3389.5e3
Z_TOP = 1300.0
REDS = LinearSegmentedColormap.from_list(
    "reds", [(0.0, "#fde0dd"), (0.25, "#fcae91"), (0.5, "#fb6a4a"), (0.75, "#cb181d"),
             (1.0, "#67000d")])
# off-nadir angle theta_n: 0 = straight down, 90 = horizontal. 88 deg is the
# shallowest (the ray from 1300 m only reaches the ground below 88.41 deg).
NADIR = np.unique(np.concatenate([np.arange(0.0, 80.0, 1.0), np.arange(80.0, 88.0 + 1e-9, 0.25)]))
MARK = ((80, "#0050ff"), (60, "#00a651"))     # = 10 and 30 deg below the horizontal
Z0S = np.arange(25.0, Z_TOP + 1e-9, 25.0)
H = np.arange(0.0, Z_TOP + 1e-9, 1.0)


def weights(nadir, z0s, h):
    """W[a, z, h] such that tau[a, z] = W[a, z, :] @ beta(h): spherical Mars,
    off-nadir angle, tau = int beta (R+h) / sqrt((R+h)^2 - (R+z0)^2 sin^2 theta_n) dh."""
    tn = np.radians(nadir)[:, None, None]
    r0 = (R_MARS + z0s)[None, :, None]
    rh = (R_MARS + h)[None, None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        g = rh / np.sqrt(rh ** 2 - (r0 * np.sin(tn)) ** 2)
    g = np.where(h[None, None, :] <= z0s[None, :, None] + 1e-9, g, 0.0)
    dh = h[1] - h[0]
    tw = np.full(len(h), dh)
    tw[0] = dh / 2
    end = np.isclose(h[None, :], z0s[:, None])
    W = np.where(end[None], g * dh / 2, g * tw)
    if not np.all(np.isfinite(W)):
        raise ValueError("ray misses the ground for some (angle, z0): lower the largest off-nadir angle")
    return W


def nadir_axis(ax, top_labels=True):
    """Linear off-nadir axis with the angle below the horizontal on top."""
    ax.set_xlim(0, 88)
    ax.set_xticks([0, 10, 20, 30, 40, 50, 60, 70, 80, 88])
    ax.set_xlabel("off-nadir angle θₙ (°; 0 = straight down)")
    top = ax.secondary_xaxis("top", functions=(lambda x: 90 - x, lambda x: 90 - x))
    top.set_xticks([90, 60, 45, 30, 20, 10, 2])
    if top_labels:
        top.set_xlabel("angle below horizontal (°)", fontsize=9)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, default=50.0)
    ap.add_argument("--lon", type=float, default=188.0)
    ap.add_argument("--out", default=os.path.join(HERE, "figures", "fig1_tau_nadir_altitude"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    # annual + diurnal mean field, z = 0 added (constant below the lowest level)
    b = xr.open_dataset(SRC)["bext_067um"].mean(("ls", "localtime")).transpose("lat", "lon", "height")
    zs = np.concatenate([[0.0], b.height.values])
    vals = np.concatenate([b.values[:, :, :1], b.values], axis=2)
    f = RegularGridInterpolator((b.lat.values, b.lon.values, zs), np.log(vals), method="pchip")
    col = np.exp(f(np.column_stack([np.full_like(H, args.lat), np.full_like(H, args.lon), H])))

    tau = weights(NADIR, Z0S, H) @ col                               # (angle, z0)

    fig, ax = plt.subplots(figsize=(10, 6.5), constrained_layout=True)
    pc = ax.pcolormesh(NADIR, Z0S, tau.T, cmap=REDS, shading="auto",
                       norm=LogNorm(vmin=tau.min(), vmax=tau.max()))
    cs = ax.contour(NADIR, Z0S, tau.T, levels=[0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2],
                    colors="k", linewidths=0.8)
    ax.clabel(cs, fmt="τ=%g", fontsize=9)
    for a, c in MARK:
        ax.axvline(a, color=c, lw=2, ls="--")
        ax.text(a - 0.8, 1230, f"θₙ = {a}°", color=c, fontsize=11, weight="bold", ha="right")
    nadir_axis(ax)
    ax.set_ylabel("starting height above surface z₀ (m)")
    ax.set_title("Fig 1. Slant τ (0.67 µm) vs off-nadir angle and starting height\n"
                 f"MCD annual & daily mean, origin {args.lat}°N {args.lon}°E")
    fig.colorbar(pc, ax=ax, label="τ")
    fig.savefig(args.out + ".png", dpi=140)

    A, Z = np.meshgrid(NADIR, Z0S, indexing="ij")
    pd.DataFrame(dict(nadir_deg=A.ravel(), z0_m=Z.ravel(), tau=tau.ravel())) \
        .to_csv(args.out + ".csv", index=False, float_format="%.6g")
    for a in (0, 60, 80, 88):
        j = int(np.argmin(np.abs(NADIR - a)))
        print(f"  theta_n = {a} deg from 1300 m: tau = {tau[j, -1]:.4f}")
    print(f"wrote {args.out}.png, {args.out}.csv")


if __name__ == "__main__":
    main()
