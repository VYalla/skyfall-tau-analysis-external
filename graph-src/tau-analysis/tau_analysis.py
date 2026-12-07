#!/usr/bin/env python3
"""
How slant dust optical depth tau depends on ray angle and starting altitude
over Arcadia Planitia, and the largest tau the MCD climatology gives.
Method and results are written up in tau_analysis.md.

tau for a straight ray leaving height z0 at angle theta below the local
horizontal, over a spherical Mars, for a column beta(h):

    tau(theta, z0) = int_0^z0 beta(h) (R+h) / sqrt((R+h)^2 - (R+z0)^2 cos^2 theta) dh

(from (R+h) cos e(h) = (R+z0) cos theta along a straight line). The flat-Mars
limit is tau = tau_vertical / sin(theta).

Input : ../../mcd-data/extinction-coeffient-profile/bext_arcadia.nc
Output: fig1..fig5 PNGs, tau_tables.csv, tau_max_conditions.csv, printed summary
Run inside the `mcd` conda env:  python tau_analysis.py
"""
import os
import sys

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap, LogNorm
from scipy.interpolate import PchipInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from gradient_3d import RED_SCALE, make_interp  # noqa: E402
from ray_trace_tau import R_MARS, SRC, Z_TOP, load_field  # noqa: E402

matplotlib.use("Agg")
REDS = LinearSegmentedColormap.from_list("reds", [(p, c) for p, c in RED_SCALE])
START = (50.0, 188.0)                     # reference origin used throughout the study
ANGLES = np.unique(np.concatenate([np.arange(2.0, 10.0, 0.25),   # deg below horizontal
                                   np.arange(10.0, 90.0 + 1e-9, 1.0)]))
Z0S = np.arange(25.0, Z_TOP + 1e-9, 25.0)  # starting heights (m)
H = np.arange(0.0, Z_TOP + 1e-9, 1.0)      # integration grid (m)
KEY_ANGLES = [2, 5, 10, 15, 20, 30, 45, 60, 90]
KEY_Z0 = [100, 300, 500, 800, 1000, 1300]


def dip_angle(z0):
    """Angle below horizontal of the geometric horizon seen from height z0 (deg)."""
    return np.degrees(np.arccos(R_MARS / (R_MARS + z0)))


def weights(angles=ANGLES, z0s=Z0S, h=H, spherical=True):
    """W[a, z, h] such that tau[a, z] = W[a, z, :] @ beta(h) (beta in m^-1)."""
    th = np.radians(angles)[:, None, None]
    r0 = (R_MARS + z0s)[None, :, None]
    rh = (R_MARS + h)[None, None, :]
    if spherical:
        arg = rh ** 2 - (r0 * np.cos(th)) ** 2
        with np.errstate(invalid="ignore", divide="ignore"):
            g = rh / np.sqrt(arg)
    else:
        g = np.broadcast_to(1.0 / np.sin(th), (len(angles), len(z0s), len(h))).copy()
    mask = h[None, None, :] <= z0s[None, :, None] + 1e-9
    g = np.where(mask, g, 0.0)
    # trapezoid weights on the uniform h grid, with the end at h = z0
    dh = h[1] - h[0]
    tw = np.full(len(h), dh)
    tw[0] = dh / 2
    end = np.isclose(h[None, :], z0s[:, None])                      # (z, h)
    W = g * tw[None, None, :]
    W = np.where(end[None, :, :], g * dh / 2, W)
    if not np.all(np.isfinite(W)):
        raise ValueError("ray misses the ground for some (angle, z0): raise the minimum angle")
    return W


def columns_fine(zs_native, b_cols):
    """log-PCHIP each native column (..., nz) onto H; beta held constant below lowest level."""
    z = np.concatenate([[0.0], zs_native])
    b = np.concatenate([b_cols[..., :1], b_cols], axis=-1)
    return np.exp(PchipInterpolator(z, np.log(b), axis=-1)(H))


def trace_sphere(interp, lat0, lon0, z0, elev, az=0.0, n=4000):
    """Full 3D ray over a sphere through the 3D field (validation of the column method)."""
    th, al, r0 = np.radians(elev), np.radians(az), R_MARS + z0
    disc = (r0 * np.sin(th)) ** 2 - (r0 ** 2 - R_MARS ** 2)
    s_end = r0 * np.sin(th) - np.sqrt(disc)
    s = np.linspace(0, s_end, n)
    px, py, pz = s * np.cos(th) * np.sin(al), s * np.cos(th) * np.cos(al), r0 - s * np.sin(th)
    h = np.maximum(np.sqrt(px ** 2 + py ** 2 + pz ** 2) - R_MARS, 0)
    phi = np.arctan2(np.hypot(px, py), pz)
    la1 = np.radians(lat0)
    la2 = np.arcsin(np.sin(la1) * np.cos(phi) + np.cos(la1) * np.sin(phi) * np.cos(al))
    lo2 = np.radians(lon0) + np.arctan2(np.sin(al) * np.sin(phi) * np.cos(la1),
                                        np.cos(phi) - np.sin(la1) * np.sin(la2))
    b = interp(np.column_stack([np.degrees(la2), np.degrees(lo2), h]))
    return np.trapezoid(b, s)


def main():
    W = weights()
    Wflat = weights(spherical=False)
    Wm = W.reshape(-1, len(H))
    ia = {a: int(np.argmin(np.abs(ANGLES - a))) for a in KEY_ANGLES}
    iz = {z: int(np.argmin(np.abs(Z0S - z))) for z in KEY_Z0}
    iz_top = len(Z0S) - 1

    # ---------- 1. mean conditions at the reference origin ----------
    lats, lons, zs, vals, _ = load_field("vis", None, None)
    interp = make_interp(lats, lons, zs, vals)
    bcol = interp(np.column_stack([np.full_like(H, START[0]), np.full_like(H, START[1]), H]))
    tau_mean = W @ bcol                                             # (angle, z0)
    tau_mean_flat = Wflat @ bcol

    # validation: column method vs full 3D ray trace
    val = []
    for a in (2, 5, 10, 30, 60):
        full = trace_sphere(interp, *START, Z_TOP, a)
        val.append((a, tau_mean[ia[a], iz_top], full, tau_mean_flat[ia[a], iz_top]))

    # ---------- 2. every native column, every season and local time ----------
    ds = xr.open_dataset(SRC)["bext_067um"].transpose("ls", "localtime", "lat", "lon", "height")
    zs_nat = ds.height.values
    ls, lt, glat, glon = ds.ls.values, ds.localtime.values, ds.lat.values, ds.lon.values
    na, nz = len(ANGLES), len(Z0S)
    tmax = np.full((na, nz), -np.inf)
    tmin = np.full((na, nz), np.inf)
    tsum = np.zeros((na, nz))
    targ = np.zeros((na, nz, 4), dtype=int)                         # ls, lt, lat, lon indices
    tau_top = {a: np.zeros((len(ls), len(lt), len(glat), len(glon))) for a in (10, 30)}
    ncol = 0
    for i in range(len(ls)):
        cols = columns_fine(zs_nat, ds.isel(ls=i).values)           # (lt, lat, lon, H)
        flat = cols.reshape(-1, len(H))
        t = (Wm @ flat.T).reshape(na, nz, *cols.shape[:3])          # (a, z, lt, lat, lon)
        tf = t.reshape(na, nz, -1)
        k = tf.argmax(-1)
        better = tf.max(-1) > tmax
        tmax = np.where(better, tf.max(-1), tmax)
        idx = np.stack(np.unravel_index(k, cols.shape[:3]), -1)
        targ[better] = np.concatenate([np.full((*k.shape, 1), i), idx], -1)[better]
        tmin = np.minimum(tmin, tf.min(-1))
        tsum += tf.sum(-1)
        ncol += tf.shape[-1]
        for a in (10, 30):
            tau_top[a][i] = t[ia[a], iz_top]
    tavg = tsum / ncol

    # seasonal cycle at the reference origin (linear in lat/lon to the origin)
    dso = xr.open_dataset(SRC)["bext_067um"].interp(lat=START[0], lon=START[1]) \
        .transpose("ls", "localtime", "height")
    cols_o = columns_fine(zs_nat, dso.values)                       # (ls, lt, H)
    t_o = np.einsum("azh,slh->azsl", W, cols_o)                     # (a, z, ls, lt)

    # ---------- tables ----------
    rows = []
    for a in KEY_ANGLES:
        for z in KEY_Z0:
            j, k = ia[a], iz[z]
            rows.append(dict(angle_deg=a, z0_m=z,
                             tau_mean_at_origin=tau_mean[j, k],
                             tau_flat_mean_at_origin=tau_mean_flat[j, k],
                             tau_origin_season_min=t_o[j, k].min(),
                             tau_origin_season_max=t_o[j, k].max(),
                             tau_all_min=tmin[j, k], tau_all_mean=tavg[j, k],
                             tau_all_max=tmax[j, k]))
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(HERE, "tau_tables.csv"), index=False, float_format="%.5f")
    mx = []
    for a in KEY_ANGLES:
        j = ia[a]
        s_, l_, y_, x_ = targ[j, iz_top]
        mx.append(dict(angle_deg=a, z0_m=Z_TOP, tau_max=tmax[j, iz_top],
                       ls_deg=ls[s_], localtime_h=lt[l_], lat=glat[y_], lon=glon[x_],
                       tau_mean_all=tavg[j, iz_top], tau_min_all=tmin[j, iz_top]))
    mxt = pd.DataFrame(mx)
    mxt.to_csv(os.path.join(HERE, "tau_max_conditions.csv"), index=False, float_format="%.5f")

    # ---------- figures ----------
    # Fig 1: tau(angle, z0) map at the origin, mean conditions
    fig, ax = plt.subplots(figsize=(10, 6.5), constrained_layout=True)
    pc = ax.pcolormesh(ANGLES, Z0S, tau_mean.T, cmap=REDS, shading="auto",
                       norm=LogNorm(vmin=tau_mean.min(), vmax=tau_mean.max()))
    cs = ax.contour(ANGLES, Z0S, tau_mean.T, levels=[0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2],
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
    ax.set_title(f"Fig 1. Slant τ (0.67 µm) vs angle and starting height\n"
                 f"MCD annual & daily mean, origin {START[0]}°N {START[1]}°E")
    fig.colorbar(pc, ax=ax, label="τ")
    fig.savefig(os.path.join(HERE, "fig1_tau_angle_altitude.png"), dpi=140)

    # Fig 2: tau vs angle for several z0, and spherical/flat ratio
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.5), constrained_layout=True)
    shades = REDS(np.linspace(0.3, 1.0, len(KEY_Z0)))
    for c, z in zip(shades, KEY_Z0):
        a1.plot(ANGLES, tau_mean[:, iz[z]], color=c, lw=2, label=f"z₀ = {z} m")
        a2.plot(ANGLES, tau_mean[:, iz[z]] / tau_mean_flat[:, iz[z]], color=c, lw=2,
                label=f"z₀ = {z} m (horizon dip {dip_angle(z):.2f}°)")
    a1.plot(ANGLES, tau_mean_flat[:, iz_top], "k:", lw=1.5, label="z₀ = 1300 m, flat Mars")
    for a in (10, 30):
        a1.axvline(a, color="#888", lw=0.8, ls="--")
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xticks([2, 3, 5, 10, 20, 30, 45, 60, 90])
    a1.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    a1.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
    a1.set_xlabel("ray angle below horizontal (°)")
    a1.set_ylabel("τ")
    a1.set_title("Fig 2a. τ vs angle (log–log): τ ∝ 1/sin θ")
    a1.grid(alpha=0.3, which="both")
    a1.legend()
    a2.set_xscale("log")
    a2.set_xticks([2, 3, 5, 10, 20, 30, 45, 60, 90])
    a2.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    a2.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
    a2.set_xlabel("ray angle below horizontal (°)")
    a2.set_ylabel("τ spherical / τ flat")
    a2.set_title("Fig 2b. Effect of Mars' curvature")
    a2.grid(alpha=0.3, which="both")
    a2.legend(fontsize=9)
    fig.savefig(os.path.join(HERE, "fig2_tau_vs_angle.png"), dpi=140)

    # Fig 3: tau vs z0 for 10 and 30 deg with variability
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.5), constrained_layout=True)
    for a, c in ((10, "#0050ff"), (30, "#00a651")):
        j = ia[a]
        a1.fill_between(Z0S, tmin[j], tmax[j], color=c, alpha=0.10, lw=0)
        a1.fill_between(Z0S, t_o[j].min((1, 2)), t_o[j].max((1, 2)), color=c, alpha=0.25, lw=0)
        a1.plot(Z0S, tau_mean[j], color=c, lw=2.5, label=f"{a}°: mean at origin")
        a1.plot(Z0S, tmax[j], color=c, lw=1, ls="--", label=f"{a}°: max anywhere, any time")
        frac = tau_mean[j] / tau_mean[j, iz_top]
        a2.plot(Z0S, frac, color=c, lw=2.5, label=f"{a}°")
    a1.set_xlabel("starting height z₀ (m)")
    a1.set_ylabel("τ")
    a1.set_title("Fig 3a. τ vs starting height\n"
                 "dark band: season & time-of-day range at origin; light band: whole region")
    a1.grid(alpha=0.3)
    a1.legend()
    a2.plot(Z0S, Z0S / Z_TOP, "k:", label="if β were uniform with height")
    a2.set_xlabel("starting height z₀ (m)")
    a2.set_ylabel("τ(z₀) / τ(1300 m)")
    a2.set_title("Fig 3b. Share of the 1300 m τ reached from lower heights\n(10° and 30° curves coincide)")
    a2.grid(alpha=0.3)
    a2.legend()
    fig.savefig(os.path.join(HERE, "fig3_tau_vs_altitude.png"), dpi=140)

    # Fig 4: max tau
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.5), constrained_layout=True)
    a1.fill_between(ANGLES, tmin[:, iz_top], tmax[:, iz_top], color="#fb6a4a", alpha=0.25, lw=0,
                    label="range over all locations, seasons, times")
    a1.plot(ANGLES, tmax[:, iz_top], color="#67000d", lw=2.5, label="maximum")
    a1.plot(ANGLES, tavg[:, iz_top], color="#cb181d", lw=1.5, ls="--", label="mean")
    a1.plot(ANGLES, tmin[:, iz_top], color="#fcae91", lw=1.5, label="minimum")
    for a in (10, 30):
        j = ia[a]
        a1.plot(a, tmax[j, iz_top], "o", color="#67000d")
        a1.annotate(f"{a}°: max {tmax[j, iz_top]:.3f}", (a, tmax[j, iz_top]),
                    textcoords="offset points", xytext=(8, 6), fontsize=10)
    a1.set_xscale("log")
    a1.set_yscale("log")
    a1.set_xticks([2, 3, 5, 10, 20, 30, 45, 60, 90])
    a1.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
    a1.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
    a1.set_xlabel("ray angle below horizontal (°)")
    a1.set_ylabel("τ from z₀ = 1300 m")
    a1.set_title("Fig 4a. Largest τ in the MCD climatology vs angle (z₀ = 1300 m)")
    a1.grid(alpha=0.3, which="both")
    a1.legend()
    bins = np.linspace(0, max(tau_top[10].max(), tau_top[30].max()) * 1.02, 60)
    for a, c in ((10, "#0050ff"), (30, "#00a651")):
        a2.hist(tau_top[a].ravel(), bins=bins, color=c, alpha=0.6,
                label=f"{a}°: median {np.median(tau_top[a]):.3f}, 95th pct "
                      f"{np.percentile(tau_top[a], 95):.3f}, max {tau_top[a].max():.3f}")
    a2.set_xlabel("τ from z₀ = 1300 m")
    a2.set_ylabel("number of (location, season, time) cases")
    a2.set_title(f"Fig 4b. Distribution over {tau_top[10].size:,} cases "
                 f"(64 locations × 72 Ls × 12 local times)")
    a2.legend()
    fig.savefig(os.path.join(HERE, "fig4_max_tau.png"), dpi=140)

    # Fig 5: like 4a, but for every starting height; one panel each for min / mean / max
    z_lines = np.arange(100.0, Z_TOP + 1e-9, 100.0)
    znorm = matplotlib.colors.Normalize(vmin=0.0, vmax=Z_TOP)
    zcmap = LinearSegmentedColormap.from_list("zreds", REDS(np.linspace(0.25, 1.0, 256)))
    fig, axs = plt.subplots(1, 3, figsize=(18, 6), sharey=True, constrained_layout=True)
    for ax, (name, arr) in zip(axs, (("Minimum", tmin), ("Mean", tavg), ("Maximum", tmax))):
        for z in z_lines:
            k = int(np.argmin(np.abs(Z0S - z)))
            ax.plot(ANGLES, arr[:, k], color=zcmap(znorm(z)), lw=2 if z == Z_TOP else 1.4)
        for a, c in ((10, "#0050ff"), (30, "#00a651")):
            j = ia[a]
            ax.axvline(a, color=c, lw=1, ls="--", alpha=0.7)
            ax.plot(a, arr[j, iz_top], "o", color=c, ms=6, zorder=5)
            ax.annotate(f"{a}°, 1300 m: {arr[j, iz_top]:.3f}", (a, arr[j, iz_top]),
                        textcoords="offset points", xytext=(6, 6), fontsize=10, color=c,
                        weight="bold")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks([2, 3, 5, 10, 20, 30, 45, 60, 90])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel("ray angle below horizontal (°)")
        ax.set_title(f"{name} over all locations, seasons, times")
        ax.grid(alpha=0.3, which="both")
    axs[0].set_ylabel("τ (0.67 µm)")
    sm = matplotlib.cm.ScalarMappable(norm=znorm, cmap=zcmap)
    cb = fig.colorbar(sm, ax=axs, pad=0.01, ticks=z_lines[1::2].tolist() + [0])
    cb.set_label("starting height z₀ (m); lines every 100 m")
    fig.suptitle("Fig 5. Slant τ vs angle and starting height over Arcadia Planitia: "
                 f"minimum, mean and maximum of {tau_top[10].size:,} MCD columns",
                 fontsize=13)
    fig.savefig(os.path.join(HERE, "fig5_tau_angle_altitude_minmeanmax.png"), dpi=140)

    # ---------- summary ----------
    pd.set_option("display.width", 200)
    print("Validation (origin, z0 = 1300 m): angle, column method, full 3D trace, flat")
    for v in val:
        print(f"  {v[0]:>3}°  {v[1]:.5f}  {v[2]:.5f}  (diff {100 * (v[1] / v[2] - 1):+.3f}%)  flat {v[3]:.5f}")
    print("\nKey table:")
    print(tab.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print("\nMax tau from 1300 m and where/when:")
    print(mxt.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print(f"\nHorizon dip angle: {dip_angle(Z_TOP):.3f}° at 1300 m, {dip_angle(100):.3f}° at 100 m")


if __name__ == "__main__":
    main()
