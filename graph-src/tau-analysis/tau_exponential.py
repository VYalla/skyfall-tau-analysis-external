#!/usr/bin/env python3
"""
Fig 5 of tau_analysis.py redone with an exponential extinction profile

    beta_ext(z) = b0 * exp(-z / H)

fitted to every MCD column (64 locations x 72 Ls x 12 local times).

Fit: least squares on log(beta) over the 0-1300 m column after the same
log-PCHIP interpolation onto a 1 m grid used in tau_analysis.py, so every
metre of height counts equally (fitting the 8 native levels directly would
over-weight the 4 levels below 200 m). Columns where beta grows with height
get H < 0 and are kept as fitted (the formula still applies).

tau then uses the same spherical-Mars weight matrix as tau_analysis.py. For a
flat Mars it has the closed form tau = b0 H (1 - exp(-z0/H)) / sin(theta),
which is printed as a check.

Output: fig6_tau_exponential_minmeanmax.png, fig6b_exponential_fit.png,
        tau_exponential_fits.csv (b0, H per column), printed summary
Run inside the `mcd` conda env:  python tau_exponential.py
"""
import os

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from matplotlib.colors import LinearSegmentedColormap

from tau_analysis import (ANGLES, H, HERE, REDS, SRC, Z0S, Z_TOP, columns_fine,
                          weights)

matplotlib.use("Agg")


def fit_exp(cols):
    """cols (..., len(H)) -> b0 (m^-1), H_scale (m), rms log residual."""
    A = np.column_stack([np.ones_like(H), -H])
    y = np.log(cols.reshape(-1, len(H))).T
    c = np.linalg.pinv(A) @ y                                   # (2, n)
    rms = np.sqrt(((y - A @ c) ** 2).mean(0))
    shp = cols.shape[:-1]
    return np.exp(c[0]).reshape(shp), (1.0 / c[1]).reshape(shp), rms.reshape(shp)


def main():
    W = weights()
    Wm = W.reshape(-1, len(H))
    na, nz = len(ANGLES), len(Z0S)
    ia = {a: int(np.argmin(np.abs(ANGLES - a))) for a in (10, 30)}
    iz_top = nz - 1

    ds = xr.open_dataset(SRC)["bext_067um"].transpose("ls", "localtime", "lat", "lon", "height")
    zs_nat = ds.height.values
    ls, lt, glat, glon = ds.ls.values, ds.localtime.values, ds.lat.values, ds.lon.values

    tmax = np.full((na, nz), -np.inf)
    tmin = np.full((na, nz), np.inf)
    tsum = np.zeros((na, nz))
    targ = np.zeros((na, nz, 4), dtype=int)
    b0s = np.zeros((len(ls), len(lt), len(glat), len(glon)))
    Hs, rmss = np.zeros_like(b0s), np.zeros_like(b0s)
    tsum_mcd = np.zeros((na, nz))                                # same columns, MCD profile
    tmax_mcd, tmin_mcd = np.full((na, nz), -np.inf), np.full((na, nz), np.inf)
    ncol = 0
    for i in range(len(ls)):
        cols = columns_fine(zs_nat, ds.isel(ls=i).values)       # (lt, lat, lon, H)
        b0, Hsc, rms = fit_exp(cols)
        b0s[i], Hs[i], rmss[i] = b0, Hsc, rms
        expcols = b0[..., None] * np.exp(-H / Hsc[..., None])
        for prof, which in ((expcols, "exp"), (cols, "mcd")):
            tf = (Wm @ prof.reshape(-1, len(H)).T).reshape(na, nz, -1)
            if which == "exp":
                k = tf.argmax(-1)
                better = tf.max(-1) > tmax
                tmax = np.where(better, tf.max(-1), tmax)
                idx = np.stack(np.unravel_index(k, cols.shape[:3]), -1)
                targ[better] = np.concatenate([np.full((*k.shape, 1), i), idx], -1)[better]
                tmin = np.minimum(tmin, tf.min(-1))
                tsum += tf.sum(-1)
                ncol += tf.shape[-1]
            else:
                tmax_mcd = np.maximum(tmax_mcd, tf.max(-1))
                tmin_mcd = np.minimum(tmin_mcd, tf.min(-1))
                tsum_mcd += tf.sum(-1)
    tavg, tavg_mcd = tsum / ncol, tsum_mcd / ncol

    # closed-form flat-Mars check on the maximum column at 30 deg, z0 = 1300 m
    i, l, a_, o_ = targ[ia[30], iz_top]
    b0c, Hc = b0s[i, l, a_, o_], Hs[i, l, a_, o_]
    flat = b0c * Hc * (1 - np.exp(-Z_TOP / Hc)) / np.sin(np.radians(30))

    # ---------- Fig 6: same layout as Fig 5 ----------
    z_lines = np.arange(100.0, Z_TOP + 1e-9, 100.0)
    znorm = matplotlib.colors.Normalize(vmin=0.0, vmax=Z_TOP)
    zcmap = LinearSegmentedColormap.from_list("zreds", REDS(np.linspace(0.25, 1.0, 256)))
    fig, axs = plt.subplots(1, 3, figsize=(18, 6), sharey=True, constrained_layout=True)
    panels = (("Minimum", tmin, tmin_mcd), ("Mean", tavg, tavg_mcd), ("Maximum", tmax, tmax_mcd))
    for ax, (name, arr, ref) in zip(axs, panels):
        for z in z_lines:
            k = int(np.argmin(np.abs(Z0S - z)))
            ax.plot(ANGLES, arr[:, k], color=zcmap(znorm(z)), lw=2 if z == Z_TOP else 1.4)
        ax.plot(ANGLES, ref[:, iz_top], color="k", lw=1.2, ls=":",
                label="1300 m with the MCD profile (Fig 5)")
        for a, c in ((10, "#0050ff"), (30, "#00a651")):
            j = ia[a]
            ax.axvline(a, color=c, lw=1, ls="--", alpha=0.7)
            ax.plot(a, arr[j, iz_top], "o", color=c, ms=6, zorder=5)
            ax.annotate(f"{a}°, 1300 m: {arr[j, iz_top]:.3f}\n(MCD profile {ref[j, iz_top]:.3f})",
                        (a, arr[j, iz_top]), textcoords="offset points", xytext=(6, 6),
                        fontsize=9.5, color=c, weight="bold")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks([2, 3, 5, 10, 20, 30, 45, 60, 90])
        ax.get_xaxis().set_major_formatter(matplotlib.ticker.ScalarFormatter())
        ax.get_xaxis().set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_xlabel("ray angle below horizontal (°)")
        ax.set_title(f"{name} over all locations, seasons, times")
        ax.grid(alpha=0.3, which="both")
        ax.legend(loc="lower left", fontsize=9)
    axs[0].set_ylabel("τ (0.67 µm)")
    sm = matplotlib.cm.ScalarMappable(norm=znorm, cmap=zcmap)
    cb = fig.colorbar(sm, ax=axs, pad=0.01, ticks=z_lines[1::2].tolist() + [0])
    cb.set_label("starting height z₀ (m); lines every 100 m")
    fig.suptitle("Fig 6. Slant τ with an exponential profile β(z) = b₀·exp(−z/H) fitted to each "
                 f"of {ncol:,} MCD columns: minimum, mean and maximum", fontsize=13)
    fig.savefig(os.path.join(HERE, "fig6_tau_exponential_minmeanmax.png"), dpi=140)

    # ---------- Fig 6b: what the fit looks like ----------
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(17, 5), constrained_layout=True)
    mean_col = columns_fine(zs_nat, ds.mean(("ls", "localtime", "lat", "lon")).values)
    mb0, mH, _ = fit_exp(mean_col)
    i, l, a_, o_ = targ[ia[10], iz_top]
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
    fig.savefig(os.path.join(HERE, "fig6b_exponential_fit.png"), dpi=140)

    # ---------- numbers ----------
    L, T, LA, LO = np.meshgrid(ls, lt, glat, glon, indexing="ij")
    pd.DataFrame(dict(ls=L.ravel(), localtime=T.ravel(), lat=LA.ravel(), lon=LO.ravel(),
                      b0_per_km=b0s.ravel() * 1e3, H_m=Hs.ravel(), rms_log=rmss.ravel())) \
        .to_csv(os.path.join(HERE, "tau_exponential_fits.csv"), index=False, float_format="%.5g")

    print(f"Exponential fit over {ncol} columns: median H {np.median(Hs[pos]):.0f} m, "
          f"{(~pos).sum()} columns with H < 0, median rms(log) {np.median(rmss):.4f}")
    print(f"Mean-column fit: b0 = {mb0 * 1e3:.4f} km^-1, H = {mH:.0f} m")
    print(f"Flat closed-form check (max column, 30 deg, 1300 m): {flat:.4f} "
          f"vs spherical matrix {tmax[ia[30], iz_top]:.4f}")
    print("\nz0 = 1300 m      exponential (min / mean / max)    MCD profile (min / mean / max)")
    for a in (2, 5, 10, 15, 20, 30, 45, 60, 90):
        j = int(np.argmin(np.abs(ANGLES - a)))
        print(f"  {a:>3}°   {tmin[j, iz_top]:.4f} / {tavg[j, iz_top]:.4f} / {tmax[j, iz_top]:.4f}"
              f"      {tmin_mcd[j, iz_top]:.4f} / {tavg_mcd[j, iz_top]:.4f} / "
              f"{tmax_mcd[j, iz_top]:.4f}")
    j = ia[10]
    i, l, a_, o_ = targ[j, iz_top]
    print(f"\nMax (exp) at 10 deg, 1300 m: Ls {ls[i]:g}, {lt[l]:g} h, {glat[a_]}N {glon[o_]}E")
    print("Max ratio exp/MCD over all (angle, z0): "
          f"min {np.min(tmax / tmax_mcd):.3f}, max {np.max(tmax / tmax_mcd):.3f}; "
          f"mean ratio {np.min(tavg / tavg_mcd):.3f}-{np.max(tavg / tavg_mcd):.3f}; "
          f"min ratio {np.min(tmin / tmin_mcd):.3f}-{np.max(tmin / tmin_mcd):.3f}")


if __name__ == "__main__":
    main()
