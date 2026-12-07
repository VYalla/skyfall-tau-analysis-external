#!/usr/bin/env python3
"""
Step 04 (Fig 1): slant dust optical depth tau vs ray angle and starting height
at the reference point 50N 188E, for the annual and diurnal mean MCD field.

Profile: beta(z) from the 3D mean field, PCHIP-interpolated in log(beta)
(lat, lon, z) to the point, on a 1 m height grid; beta is held constant below
the lowest MCD level (~4.5 m).

Path: a straight ray leaving height z0 at angle theta below the local
horizontal over a spherical Mars (R = 3389.5 km). (R+h) cos(elevation) is
constant along a straight line, so

    tau(theta, z0) = int_0^z0 beta(h) (R+h) / sqrt((R+h)^2 - (R+z0)^2 cos^2 theta) dh

which reduces to tau_vertical / sin(theta) for a flat planet. Angles 2-90 deg
(the ray from 1300 m only reaches the ground above the 1.59 deg horizon dip),
starting heights 25-1300 m.

Input : data/bext_arcadia.nc   (step 02)
Output: figures/fig1_tau_angle_altitude.png, figures/fig1_tau_angle_altitude.csv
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
SRC = os.path.join(HERE, "data", "bext_arcadia.nc")
R_MARS = 3389.5e3
Z_TOP = 1300.0
REDS = LinearSegmentedColormap.from_list(
    "reds", [(0.0, "#fde0dd"), (0.25, "#fcae91"), (0.5, "#fb6a4a"), (0.75, "#cb181d"),
             (1.0, "#67000d")])
ANGLES = np.unique(np.concatenate([np.arange(2.0, 10.0, 0.25), np.arange(10.0, 90.0 + 1e-9, 1.0)]))
Z0S = np.arange(25.0, Z_TOP + 1e-9, 25.0)
H = np.arange(0.0, Z_TOP + 1e-9, 1.0)


def weights(angles, z0s, h):
    """W[a, z, h] such that tau[a, z] = W[a, z, :] @ beta(h) (spherical Mars, trapezoid rule)."""
    th = np.radians(angles)[:, None, None]
    r0 = (R_MARS + z0s)[None, :, None]
    rh = (R_MARS + h)[None, None, :]
    with np.errstate(invalid="ignore", divide="ignore"):
        g = rh / np.sqrt(rh ** 2 - (r0 * np.cos(th)) ** 2)
    g = np.where(h[None, None, :] <= z0s[None, :, None] + 1e-9, g, 0.0)
    dh = h[1] - h[0]
    tw = np.full(len(h), dh)
    tw[0] = dh / 2
    end = np.isclose(h[None, :], z0s[:, None])
    W = np.where(end[None], g * dh / 2, g * tw)
    if not np.all(np.isfinite(W)):
        raise ValueError("ray misses the ground for some (angle, z0): raise the minimum angle")
    return W


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, default=50.0)
    ap.add_argument("--lon", type=float, default=188.0)
    ap.add_argument("--out", default=os.path.join(HERE, "figures", "fig1_tau_angle_altitude"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    # annual + diurnal mean field, z = 0 added (constant below the lowest level)
    b = xr.open_dataset(SRC)["bext_067um"].mean(("ls", "localtime")).transpose("lat", "lon", "height")
    zs = np.concatenate([[0.0], b.height.values])
    vals = np.concatenate([b.values[:, :, :1], b.values], axis=2)
    f = RegularGridInterpolator((b.lat.values, b.lon.values, zs), np.log(vals), method="pchip")
    col = np.exp(f(np.column_stack([np.full_like(H, args.lat), np.full_like(H, args.lon), H])))

    tau = weights(ANGLES, Z0S, H) @ col                               # (angle, z0)

    fig, ax = plt.subplots(figsize=(10, 6.5), constrained_layout=True)
    pc = ax.pcolormesh(ANGLES, Z0S, tau.T, cmap=REDS, shading="auto",
                       norm=LogNorm(vmin=tau.min(), vmax=tau.max()))
    cs = ax.contour(ANGLES, Z0S, tau.T, levels=[0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2],
                    colors="k", linewidths=0.8)
    ax.clabel(cs, fmt="τ=%g", fontsize=9)
    for a, c in ((10, "#0050ff"), (30, "#00a651")):
        ax.axvline(a, color=c, lw=2, ls="--")
        ax.text(a * 1.03, 1230, f"{a}°", color=c, fontsize=11, weight="bold")
    ax.set_xscale("log")
    ax.set_xticks([2, 3, 5, 10, 20, 30, 45, 60, 90])
    ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    ax.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("ray angle below horizontal (°, log scale)")
    ax.set_ylabel("starting height above surface z₀ (m)")
    ax.set_title("Fig 1. Slant τ (0.67 µm) vs angle and starting height\n"
                 f"MCD annual & daily mean, origin {args.lat}°N {args.lon}°E")
    fig.colorbar(pc, ax=ax, label="τ")
    fig.savefig(args.out + ".png", dpi=140)

    A, Z = np.meshgrid(ANGLES, Z0S, indexing="ij")
    pd.DataFrame(dict(angle_deg=A.ravel(), z0_m=Z.ravel(), tau=tau.ravel())) \
        .to_csv(args.out + ".csv", index=False, float_format="%.6g")
    for a in (10, 30):
        j = int(np.argmin(np.abs(ANGLES - a)))
        print(f"  {a} deg from 1300 m: tau = {tau[j, -1]:.4f}")
    print(f"wrote {args.out}.png, {args.out}.csv")


if __name__ == "__main__":
    main()
