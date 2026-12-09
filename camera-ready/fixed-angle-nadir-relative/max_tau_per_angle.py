"""Per off-nadir angle: worst-case tau map (start 1300 m) and tau vs start height in the worst column.

Usage (from this folder):  python max_tau_per_angle.py ../data/bext_arcadia.nc figures
Output: figures/max_tau_XXdeg.png for each angle in ANGLES; prints the maximum and where/when.
"""
import sys, numpy as np, xarray as xr, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scipy.interpolate import PchipInterpolator

src, outdir = sys.argv[1], sys.argv[2]
R = 3389.5e3; ZT = 1300.0
H = np.arange(0, ZT + 1e-9, 1.0)
REDS = LinearSegmentedColormap.from_list("r", ["#fde0dd", "#fcae91", "#fb6a4a", "#cb181d", "#67000d"])
ANGLES = [0, 10, 20, 30, 45, 60, 70]

b = xr.open_dataset(src)["bext_067um"].transpose("ls", "localtime", "lat", "lon", "height")
LS, LT, LAT, LON = (b[k].values for k in ("ls", "localtime", "lat", "lon"))
zs = np.concatenate([[0.0], b.height.values])
v = np.concatenate([b.values[..., :1], b.values], axis=-1)
cols = np.exp(PchipInterpolator(zs, np.log(v), axis=-1)(H))      # (ls,lt,lat,lon,h)

def W(thn, z0s):
    s = np.sin(np.radians(thn))
    z0s = np.atleast_1d(z0s).astype(float)
    r0 = (R + z0s)[:, None]; rh = (R + H)[None, :]
    g = rh / np.sqrt(rh**2 - (r0 * s)**2)
    g = np.where(H[None, :] <= z0s[:, None] + 1e-9, g, 0.0)
    w = np.ones_like(H); w[0] = 0.5
    end = np.isclose(H[None, :], z0s[:, None])
    return np.where(end, g * 0.5, g * w)                          # (z0, h)

Z0 = np.arange(10, ZT + 1e-9, 10.0)
dlat, dlon = 3.75, 5.625
for a in ANGLES:
    t = cols @ W(a, [ZT])[0]                                      # (ls,lt,lat,lon)
    i = np.unravel_index(np.argmax(t), t.shape)
    m = t.max(axis=(0, 1))
    prof = W(a, Z0) @ cols[i]
    print(f"theta_n={a}: max tau={t[i]:.3f} Ls={LS[i[0]]:.0f} LT={LT[i[1]]:.0f} lat={LAT[i[2]]} lon={LON[i[3]]:.2f}")

    fig, ax = plt.subplots(1, 2, figsize=(14, 5.6), constrained_layout=True,
                           gridspec_kw=dict(width_ratios=[1.25, 1]))
    pc = ax[0].pcolormesh(np.r_[LON - dlon/2, LON[-1] + dlon/2], np.r_[LAT - dlat/2, LAT[-1] + dlat/2],
                          m, cmap=REDS, shading="flat", edgecolors="white", linewidth=1.5)
    for p, la in enumerate(LAT):
        for q, lo in enumerate(LON):
            ax[0].text(lo, la, f"{m[p,q]:.3f}", ha="center", va="center", fontsize=8,
                       color="white" if m[p, q] > m.min() + 0.7 * (m.max() - m.min()) else "black")
    ax[0].plot(LON[i[3]], LAT[i[2]], marker="s", ms=27, mfc="none", mec="black", mew=2)
    ax[0].set_xlabel("longitude (°E)"); ax[0].set_ylabel("latitude (°N)")
    ax[0].set_title(f"Worst-case τ per grid cell (max over all seasons & times)\nstart 1300 m, θₙ = {a}°", fontsize=11)
    fig.colorbar(pc, ax=ax[0], label="τ (0.67 µm)", shrink=0.9)

    ax[1].plot(prof, Z0, color="#cb181d", lw=2)
    ax[1].axvline(0.4, color="k", lw=1.2); ax[1].axvline(0.9, color="k", lw=1.2, ls="--")
    ax[1].plot(prof[-1], ZT, "o", ms=8, color="#cb181d", mec="k")
    ax[1].annotate(f"τ = {prof[-1]:.3f} at 1300 m", (prof[-1], ZT), xytext=(10, -14),
                   textcoords="offset points", fontsize=10, weight="bold",
                   bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none"))
    ax[1].set_xlim(0, 1.0); ax[1].set_ylim(0, ZT + 40)
    ax[1].grid(alpha=0.3)
    ax[1].set_xlabel("slant τ (0.67 µm)"); ax[1].set_ylabel("starting height z₀ (m)")
    ax[1].set_title(f"Worst column at θₙ = {a}°: {LAT[i[2]]:.1f}°N {LON[i[3]]:.1f}°E, "
                    f"Ls {LS[i[0]]:.0f}°, {LT[i[1]]:02.0f}:00 LT", fontsize=11)
    fig.savefig(f"{outdir}/max_tau_{a:02d}deg.png", dpi=150)
    plt.close(fig)
