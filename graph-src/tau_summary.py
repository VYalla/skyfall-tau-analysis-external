#!/usr/bin/env python3
"""
Four-panel summary of the slant optical depth (tau) of the 10 and 30 degree
rays over Arcadia Planitia.

  A. True-scale vertical slice along the ray heading: beta_ext as a heatmap
     (distance vs height, equal axes) with the rays drawn at their real angles.
  B. Vertical beta_ext profile at the start point, and tau accumulating along
     each ray as it descends.
  C. Map of the 10 deg slant tau across the region (one ray launched from
     z0 over every point).
  D. Season: tau vs solar longitude at the start point; line = diurnal mean,
     band = range over the 12 local times.

beta is interpolated with PCHIP on log(beta) (as gradient_3d.py). Slant tau is
integrated along the actual ray in panels A/B; panels C/D use
tau_slant = tau_vertical / sin(elevation), which matches the full ray
integration to ~1e-4 here because beta barely changes over the few km a ray
travels sideways.

Input : ../mcd-data/extinction-coeffient-profile/bext_arcadia.nc
Output: tau_summary.png, tau_summary.csv (panel D numbers)

Run inside the `mcd` conda env:  python tau_summary.py [--band ir] [--lat --lon --z0]
"""
import argparse
import os

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator

from gradient_3d import RED_SCALE, make_interp
from ray_trace_tau import R_MARS, SRC, Z_TOP, load_field, trace_ray

matplotlib.use("Agg")
HERE = os.path.dirname(os.path.abspath(__file__))
REDS = LinearSegmentedColormap.from_list("reds", [(p, c) for p, c in RED_SCALE])
RAY_C = {10.0: "#0050ff", 30.0: "#00a651"}


def tau_vertical(zs, beta_cols, z0, n=600):
    """Vertical tau from surface to z0 for profiles beta_cols[..., len(zs)] (log-PCHIP in z)."""
    zf = np.linspace(0.0, z0, n)
    f = PchipInterpolator(zs, np.log(beta_cols), axis=-1)
    return np.trapezoid(np.exp(f(zf)), zf, axis=-1)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, default=50.0)
    ap.add_argument("--lon", type=float, default=188.0)
    ap.add_argument("--z0", type=float, default=Z_TOP)
    ap.add_argument("--azimuth", type=float, default=0.0)
    ap.add_argument("--band", choices=["vis", "ir"], default="vis")
    ap.add_argument("--out", default=os.path.join(HERE, "tau_summary"))
    args = ap.parse_args()
    angles = [10.0, 30.0]
    band = "0.67 µm" if args.band == "vis" else "9 µm"
    var = "bext_067um" if args.band == "vis" else "bext_9um"

    # ---- annual/diurnal-mean field, rays ----
    lats, lons, zs, vals, tlabel = load_field(args.band, None, None)
    interp = make_interp(lats, lons, zs, vals)
    rays = {a: trace_ray(interp, args.lat, args.lon, args.z0, a, args.azimuth) for a in angles}

    # ---- season/local-time variation at the start point ----
    ds = xr.open_dataset(SRC)[var].interp(lat=args.lat, lon=args.lon)     # (ls, lt, height)
    zfull = np.concatenate([[0.0], ds.height.values])
    b = ds.transpose("ls", "localtime", "height").values
    b = np.concatenate([b[..., :1], b], axis=-1)
    tv = tau_vertical(zfull, b, args.z0)                                   # (ls, lt)
    ls = ds.ls.values

    # ---- map of vertical tau over the region (mean field) ----
    # vertical tau per native MCD column, then PCHIP (on log tau) across the map
    tv_native = tau_vertical(zs, vals, args.z0)                            # (lat, lon)
    mlat = np.linspace(lats[0], lats[-1], 120)
    mlon = np.linspace(lons[0], lons[-1], 160)
    f2 = RegularGridInterpolator((lats, lons), np.log(tv_native), method="pchip")
    MLA, MLO = np.meshgrid(mlat, mlon, indexing="ij")
    tv_map = np.exp(f2(np.column_stack([MLA.ravel(), MLO.ravel()]))).reshape(MLA.shape)

    # ---- figure ----
    fig = plt.figure(figsize=(15, 11), constrained_layout=True)
    gs = fig.add_gridspec(3, 2, height_ratios=[0.9, 1.1, 1.1])
    axA = fig.add_subplot(gs[0, :])
    axB = fig.add_subplot(gs[1, 0])
    axC = fig.add_subplot(gs[1, 1])
    axD = fig.add_subplot(gs[2, :])

    # A: true-scale slice along the heading
    hmax = rays[10.0]["h"][-1] * 1.05
    hd = np.linspace(-0.05 * hmax, hmax, 400)
    zz = np.linspace(0.0, Z_TOP, 200)
    H, Z = np.meshgrid(hd, zz)
    az = np.radians(args.azimuth)
    plat = args.lat + np.degrees(H * np.cos(az) / R_MARS)
    plon = args.lon + np.degrees(H * np.sin(az) / (R_MARS * np.cos(np.radians(args.lat))))
    B = interp(np.column_stack([plat.ravel(), plon.ravel(), Z.ravel()])).reshape(H.shape) * 1e3
    pcm = axA.pcolormesh(H / 1e3, Z / 1e3, B, cmap=REDS, shading="auto")
    for a, r in rays.items():
        axA.plot(r["h"] / 1e3, r["z"] / 1e3, color=RAY_C[a], lw=2.5,
                 label=f"{a:g}° below horizon: τ = {r['tau']:.3f}")
        axA.plot(r["h"][-1] / 1e3, 0, marker="v", color=RAY_C[a], ms=9, clip_on=False)
    axA.plot(0, args.z0 / 1e3, "o", mfc="white", mec="black", ms=8, label="start")
    axA.set_aspect("equal")
    axA.set_xlim(hd[0] / 1e3, hd[-1] / 1e3)
    axA.set_ylim(0, Z_TOP / 1e3)
    axA.set_xlabel(f"horizontal distance toward azimuth {args.azimuth:g}° (km)")
    axA.set_ylabel("height (km)")
    axA.set_title("A. Rays at true scale through the dust extinction field", loc="left")
    axA.legend(loc="upper right", framealpha=0.9)
    fig.colorbar(pcm, ax=axA, label=f"β_ext {band} (km⁻¹)", pad=0.01)

    # B: profile + cumulative tau
    zc = np.linspace(0, Z_TOP, 300)
    bc = interp(np.column_stack([np.full_like(zc, args.lat), np.full_like(zc, args.lon), zc]))
    axB.plot(bc * 1e3, zc, color="#a50f15", lw=2.5)
    axB.set_xlabel(f"β_ext {band} (km⁻¹)", color="#a50f15")
    axB.set_ylabel("height (m)")
    axB.set_ylim(0, Z_TOP)
    axB.tick_params(axis="x", colors="#a50f15")
    axB2 = axB.twiny()
    for a, r in rays.items():
        axB2.plot(r["tau_cum"], r["z"], color=RAY_C[a], lw=2, ls="--",
                  label=f"τ along {a:g}° ray")
    axB2.set_xlabel("τ accumulated from the start (dashed)")
    axB2.legend(loc="center right")
    axB.set_title("B. Extinction profile and τ build-up", loc="left", pad=28)

    # C: map of 10 deg slant tau
    s10 = np.sin(np.radians(10.0))
    m = axC.pcolormesh(mlon, mlat, tv_map / s10, cmap=REDS, shading="auto")
    axC.plot(args.lon, args.lat, "o", mfc="white", mec="black", ms=8)
    axC.set_xlabel("longitude (°E)")
    axC.set_ylabel("latitude (°N)")
    axC.set_title(f"C. 10° slant τ from {args.z0:.0f} m, by location\n"
                  f"(30° τ = 10° τ × {s10 / 0.5:.3f})", loc="left")
    fig.colorbar(m, ax=axC, label="τ (10° ray)")

    # D: seasonal
    for a in angles:
        s = np.sin(np.radians(a))
        t = tv / s
        axD.fill_between(ls, t.min(1), t.max(1), color=RAY_C[a], alpha=0.18, lw=0)
        axD.plot(ls, t.mean(1), color=RAY_C[a], lw=2.2,
                 label=f"{a:g}° ray (annual mean {t.mean():.3f}, range "
                       f"{t.min():.3f}–{t.max():.3f})")
    axD.set_xlim(0, 360)
    axD.set_xticks(range(0, 361, 30))
    axD.set_ylim(bottom=0)
    axD.set_xlabel("solar longitude Ls (°)   [90 = N summer solstice, 270 = N winter solstice]")
    axD.set_ylabel("τ")
    axD.set_title("D. Season: line = daily mean, band = range over the day", loc="left")
    axD.legend(loc="upper left")
    axD.grid(alpha=0.3)

    fig.suptitle(f"Dust optical depth of slant rays over Arcadia Planitia — MCD v6.2 climatology, "
                 f"{band}, start {args.lat}°N {args.lon}°E at {args.z0:.0f} m", fontsize=13)
    fig.savefig(args.out + ".png", dpi=130)

    # numbers
    import pandas as pd
    rows = {"ls": ls}
    for a in angles:
        t = tv / np.sin(np.radians(a))
        rows[f"tau{a:g}_daily_mean"] = t.mean(1)
        rows[f"tau{a:g}_daily_min"] = t.min(1)
        rows[f"tau{a:g}_daily_max"] = t.max(1)
    pd.DataFrame(rows).to_csv(args.out + ".csv", index=False, float_format="%.5f")

    print(f"{band}, start {args.lat}N {args.lon}E {args.z0:.0f} m")
    for a in angles:
        t = tv / np.sin(np.radians(a))
        print(f"  {a:g} deg: ray-traced mean-field tau = {rays[a]['tau']:.4f} | "
              f"seasonal mean {t.mean():.4f}, daily-mean range {t.mean(1).min():.4f}-"
              f"{t.mean(1).max():.4f}, full range {t.min():.4f}-{t.max():.4f}")
        tm = tv_map / np.sin(np.radians(a))
        print(f"          across region (mean field): {tm.min():.4f}-{tm.max():.4f}")
    print(f"wrote {args.out}.png, {args.out}.csv")


if __name__ == "__main__":
    main()
