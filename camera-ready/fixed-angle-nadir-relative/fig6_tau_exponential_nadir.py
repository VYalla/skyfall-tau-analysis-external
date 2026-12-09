#!/usr/bin/env python3
"""
Fig 6, nadir-relative: slant tau vs off-nadir angle and starting height with an exponential
extinction profile

    beta_ext(z) = b0 * exp(-z / H)

fitted to every MCD column (8 lat x 8 lon x 72 Ls x 12 local times = 55,296),
then the minimum, mean and maximum tau over all columns for each
(angle, starting height).

  * Column: the MCD levels, PCHIP-interpolated in log(beta) onto a 1 m grid
    0-1300 m (constant below the lowest level, ~4.5 m).
  * Fit: least squares of log(beta) on z over that 1 m grid, so every metre
    counts equally. Columns where beta grows with height get H < 0 and are
    kept as fitted.
  * Angle: off-nadir theta_n, 0 = straight down, 90 = horizontal.
  * tau: straight ray over a spherical Mars (R = 3389.5 km),
        tau = int_0^z0 beta(h) (R+h) / sqrt((R+h)^2 - (R+z0)^2 sin^2 theta_n) dh
    (flat limit: b0 H (1 - exp(-z0/H)) / cos theta_n, printed as a check).
  * The same tau with the interpolated MCD column itself is drawn as a dotted
    line (z0 = 1300 m) for comparison.

Input : ../data/bext_arcadia.nc   (step 02 of the package)
Output: figures/fig6_tau_exponential_nadir_minmeanmax.png,
        figures/fig6b_exponential_fit.png (no angle; same as the package's),
        figures/fig6_exponential_fits.csv (b0, H, fit error per column),
        figures/fig6_tau_selected_angles.csv (min/mean/max tau at theta_n = 0, 10,
        20, 30, 45, 60, 70 deg for z0 = 100-1300 m, exponential and MCD profiles)
"""
import argparse
import os

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap
from scipy.interpolate import PchipInterpolator

matplotlib.use("Agg")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "data", "bext_arcadia.nc")
R_MARS = 3389.5e3
Z_TOP = 1300.0
REDS = LinearSegmentedColormap.from_list(
    "reds", [(0.0, "#fde0dd"), (0.25, "#fcae91"), (0.5, "#fb6a4a"), (0.75, "#cb181d"),
             (1.0, "#67000d")])
# off-nadir angle theta_n: 0 = straight down, 90 = horizontal. Plotted 0-75 deg
# around the angles of interest (the ray from 1300 m reaches the ground up to 88.41 deg).
NADIR = np.arange(0.0, 75.0 + 1e-9, 0.5)
SELECTED = [0, 10, 20, 30, 45, 60, 70]          # angles of interest (deg off nadir)
SEL_Z0 = [100, 300, 500, 800, 1000, 1300]       # starting heights for the tables (m)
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


def columns_fine(zs_native, b_cols):
    """log-PCHIP native columns (..., nz) onto H; constant below the lowest level."""
    z = np.concatenate([[0.0], zs_native])
    b = np.concatenate([b_cols[..., :1], b_cols], axis=-1)
    return np.exp(PchipInterpolator(z, np.log(b), axis=-1)(H))


def fit_exp(cols):
    """cols (..., len(H)) -> b0 (m^-1), H (m), rms residual in log(beta)."""
    A = np.column_stack([np.ones_like(H), -H])
    y = np.log(cols.reshape(-1, len(H))).T
    c = np.linalg.pinv(A) @ y
    rms = np.sqrt(((y - A @ c) ** 2).mean(0))
    shp = cols.shape[:-1]
    return np.exp(c[0]).reshape(shp), (1.0 / c[1]).reshape(shp), rms.reshape(shp)


def nadir_axis(ax, top_labels=True):
    """Linear off-nadir axis with the angle below the horizontal on top."""
    ax.set_xlim(0, 75)
    ax.set_xticks(SELECTED + [75])
    ax.set_xlabel("off-nadir angle θₙ (°; 0 = straight down)")
    top = ax.secondary_xaxis("top", functions=(lambda x: 90 - x, lambda x: 90 - x))
    top.set_xticks([90 - a for a in SELECTED] + [15])
    if top_labels:
        top.set_xlabel("angle below horizontal (°)", fontsize=9)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--outdir", default=os.path.join(HERE, "figures"))
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    Wm = weights(NADIR, Z0S, H).reshape(-1, len(H))
    na, nz = len(NADIR), len(Z0S)
    ia = {a: int(np.argmin(np.abs(NADIR - a))) for a in SELECTED}
    top = nz - 1

    ds = xr.open_dataset(SRC)["bext_067um"].transpose("ls", "localtime", "lat", "lon", "height")
    zs_nat = ds.height.values
    ls, lt, glat, glon = ds.ls.values, ds.localtime.values, ds.lat.values, ds.lon.values
    shape4 = (len(ls), len(lt), len(glat), len(glon))
    b0s, Hs, rmss = np.zeros(shape4), np.zeros(shape4), np.zeros(shape4)

    stats = {k: dict(mn=np.full((na, nz), np.inf), mx=np.full((na, nz), -np.inf),
                     sm=np.zeros((na, nz))) for k in ("exp", "mcd")}
    targ = np.zeros((na, nz, 4), dtype=int)              # (ls, lt, lat, lon) of the exp maximum
    ncol = 0
    for i in range(len(ls)):
        cols = columns_fine(zs_nat, ds.isel(ls=i).values)                 # (lt, lat, lon, H)
        b0, Hsc, rms = fit_exp(cols)
        b0s[i], Hs[i], rmss[i] = b0, Hsc, rms
        expcols = b0[..., None] * np.exp(-H / Hsc[..., None])
        for key, prof in (("exp", expcols), ("mcd", cols)):
            tf = (Wm @ prof.reshape(-1, len(H)).T).reshape(na, nz, -1)
            s = stats[key]
            if key == "exp":
                better = tf.max(-1) > s["mx"]
                idx = np.stack(np.unravel_index(tf.argmax(-1), cols.shape[:3]), -1)
                targ[better] = np.concatenate([np.full((na, nz, 1), i), idx], -1)[better]
            s["mx"] = np.maximum(s["mx"], tf.max(-1))
            s["mn"] = np.minimum(s["mn"], tf.min(-1))
            s["sm"] += tf.sum(-1)
        ncol += np.prod(cols.shape[:3])
    for s in stats.values():
        s["av"] = s["sm"] / ncol
    E, M = stats["exp"], stats["mcd"]

    # ---------- Fig 6 ----------
    z_lines = np.arange(100.0, Z_TOP + 1e-9, 100.0)
    znorm = matplotlib.colors.Normalize(vmin=0.0, vmax=Z_TOP)
    zcmap = LinearSegmentedColormap.from_list("zreds", REDS(np.linspace(0.25, 1.0, 256)))
    fig, axs = plt.subplots(1, 3, figsize=(18, 6), sharey=True, constrained_layout=True)
    for ax, (name, k) in zip(axs, (("Minimum", "mn"), ("Mean", "av"), ("Maximum", "mx"))):
        arr, ref = E[k], M[k]
        for z in z_lines:
            kz = int(np.argmin(np.abs(Z0S - z)))
            ax.plot(NADIR, arr[:, kz], color=zcmap(znorm(z)), lw=2 if z == Z_TOP else 1.4)
        ax.plot(NADIR, ref[:, top], color="k", lw=1.2, ls=":",
                label="1300 m with the MCD profile itself")
        for a in SELECTED:
            j = ia[a]
            ax.axvline(a, color="#08306b", lw=0.9, ls="--", alpha=0.6)
            ax.plot(a, arr[j, top], "o", color="#08306b", ms=5, zorder=5)
            ax.annotate(f"{arr[j, top]:.3f}", (a, arr[j, top]), textcoords="offset points",
                        xytext=(0, 7), ha="center", fontsize=8.5, color="#08306b", weight="bold")
        nadir_axis(ax)
        ax.set_yscale("log")
        ax.set_title(f"{name} over all locations, seasons, times")
        ax.grid(alpha=0.3, which="both")
        ax.plot([], [], "o", color="#08306b", ms=5, label="τ from 1300 m at θₙ = 0–70°")
        ax.legend(loc="lower right", fontsize=9)
    axs[0].set_ylabel("τ (0.67 µm)")
    sm = matplotlib.cm.ScalarMappable(norm=znorm, cmap=zcmap)
    cb = fig.colorbar(sm, ax=axs, pad=0.01, ticks=z_lines[1::2].tolist() + [0])
    cb.set_label("starting height z₀ (m); lines every 100 m")
    fig.suptitle("Fig 6. Slant τ vs off-nadir angle with an exponential profile β(z) = b₀·exp(−z/H) fitted to each "
                 f"of {ncol:,} MCD columns: minimum, mean and maximum", fontsize=13)
    fig.savefig(os.path.join(args.outdir, "fig6_tau_exponential_nadir_minmeanmax.png"), dpi=140)

    # ---------- Fig 6b: the fits ----------
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(17, 5), constrained_layout=True)
    mean_col = columns_fine(zs_nat, ds.mean(("ls", "localtime", "lat", "lon")).values)
    mb0, mH, _ = fit_exp(mean_col)
    i, l, a_, o_ = targ[ia[70], top]
    max_col = columns_fine(zs_nat, ds.isel(ls=i, localtime=l, lat=a_, lon=o_).values)
    for col, b0c, Hc, c, lab in ((mean_col, mb0, mH, "#cb181d", "mean of all columns"),
                                 (max_col, b0s[i, l, a_, o_], Hs[i, l, a_, o_], "#67000d",
                                  "maximum-τ column")):
        a1.plot(col * 1e3, H, color=c, lw=2.5, label=f"{lab}: MCD")
        a1.plot(b0c * np.exp(-H / Hc) * 1e3, H, color=c, lw=1.5, ls="--",
                label=f"fit b₀ = {b0c * 1e3:.3f} km⁻¹, H = {Hc / 1e3:.2f} km")
    a1.set_xlabel("β_ext 0.67 µm (km⁻¹)")
    a1.set_ylabel("height (m)")
    a1.set_ylim(0, Z_TOP)
    a1.set_title("Example profiles and their exponential fits")
    a1.legend(fontsize=8.5)
    a1.grid(alpha=0.3)
    pos = Hs > 0
    a2.hist(np.clip(Hs[pos] / 1e3, 0, 40), bins=80, color="#cb181d")
    a2.set_xlabel("fitted scale height H (km; >40 km piled in the last bin)")
    a2.set_ylabel("number of columns")
    a2.set_title(f"Scale height (median {np.median(Hs[pos]) / 1e3:.1f} km); "
                 f"{(~pos).sum()} columns ({100 * (~pos).mean():.1f}%) have H < 0")
    a2.grid(alpha=0.3)
    a3.hist(rmss.ravel() * 100, bins=80, color="#67000d")
    a3.set_xlabel("RMS error of the fit in log β (≈ % error)")
    a3.set_ylabel("number of columns")
    a3.set_title(f"Fit quality (median {np.median(rmss) * 100:.1f}%, "
                 f"95th pct {np.percentile(rmss, 95) * 100:.1f}%)")
    a3.grid(alpha=0.3)
    fig.savefig(os.path.join(args.outdir, "fig6b_exponential_fit.png"), dpi=140)

    # ---------- numbers ----------
    L, T, LA, LO = np.meshgrid(ls, lt, glat, glon, indexing="ij")
    pd.DataFrame(dict(ls=L.ravel(), localtime=T.ravel(), lat=LA.ravel(), lon=LO.ravel(),
                      b0_per_km=b0s.ravel() * 1e3, H_m=Hs.ravel(), rms_log=rmss.ravel())) \
        .to_csv(os.path.join(args.outdir, "fig6_exponential_fits.csv"), index=False,
                float_format="%.5g")
    i, l, a_, o_ = targ[ia[60], top]
    b0c, Hc = b0s[i, l, a_, o_], Hs[i, l, a_, o_]
    flat = b0c * Hc * (1 - np.exp(-Z_TOP / Hc)) / np.cos(np.radians(60))
    print(f"{ncol} columns: median H {np.median(Hs[pos]):.0f} m, {(~pos).sum()} with H < 0, "
          f"median rms(log) {np.median(rmss):.4f}; mean-column fit b0 = {mb0 * 1e3:.4f} km^-1, "
          f"H = {mH:.0f} m")
    print(f"flat closed-form check (max column, theta_n 60 deg, 1300 m): {flat:.4f} vs {E['mx'][ia[60], top]:.4f}")
    rows = []
    for a in SELECTED:
        for z in SEL_Z0:
            j, kz = ia[a], int(np.argmin(np.abs(Z0S - z)))
            rows.append(dict(nadir_deg=a, z0_m=z,
                             exp_min=E["mn"][j, kz], exp_mean=E["av"][j, kz], exp_max=E["mx"][j, kz],
                             mcd_min=M["mn"][j, kz], mcd_mean=M["av"][j, kz], mcd_max=M["mx"][j, kz]))
    pd.DataFrame(rows).to_csv(os.path.join(args.outdir, "fig6_tau_selected_angles.csv"),
                              index=False, float_format="%.5f")
    print("theta_n, z0 = 1300 m   exponential min / mean / max   |   MCD profile min / mean / max")
    for a in SELECTED:
        j = ia[a]
        print(f"  {a:>3} deg   {E['mn'][j, top]:.4f} / {E['av'][j, top]:.4f} / {E['mx'][j, top]:.4f}"
              f"   |   {M['mn'][j, top]:.4f} / {M['av'][j, top]:.4f} / {M['mx'][j, top]:.4f}")
    i, l, a_, o_ = targ[ia[70], top]
    print(f"maximum (theta_n 70 deg, 1300 m) at Ls {ls[i]:g}, {lt[l]:g} h, {glat[a_]}N {glon[o_]}E")
    print(f"wrote figures to {args.outdir}")


if __name__ == "__main__":
    main()
