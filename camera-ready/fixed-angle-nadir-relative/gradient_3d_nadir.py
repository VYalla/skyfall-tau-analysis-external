#!/usr/bin/env python3
"""
Nadir-relative version of step 03: interactive solid box of the dust extinction field beta_ext(lat, lon, height)
over Arcadia Planitia, colored as a continuous gradient, with one slider per
axis that cuts the box back along that axis so you can see inside.

  * The box is drawn as its six faces. Moving a slider moves that axis's cut
    face; the newly exposed face shows beta on that cross-section. The
    "cut from" button next to each slider picks which end is cut away.
  * Field: PCHIP (shape-preserving cubic) interpolation of log(beta) from the
    MCD grid onto a fine regular grid; plotly shades each face smoothly.
  * Colors: single hue, light red (low beta) -> dark red (high beta), with
    color stops at percentiles of beta (--color rank, default) so the small
    change above ~200 m is visible. Hover shows the real beta value.
  * Open the HTML with a #cut=LAT,LON,Z suffix to start with cuts applied,
    e.g. gradient_3d.html#cut=50,190,600

  * Rays: straight rays from 1300 m at 50N 188E at off-nadir angles
    theta_n = 0, 10, 20, 30, 45, 60 and 70 deg (0 = straight down). At the
    scale of the region (~2000 km) all of them land within 4 km of the start,
    so the legend carries the tau values. Flat geometry: path length ds = dz / cos(theta_n),
    so tau = integral of beta along the ray = tau_vertical / cos(theta_n) when
    beta varies only with height (within 0.2% of the spherical value at 70 deg).
  * Default field: annual and diurnal mean of all 72 Ls x 12 local times.

Input : ../data/bext_arcadia.nc   (step 02 of the package)
Output: figures/gradient_3d_nadir.html (open in a browser), figures/gradient_3d_nadir.png

    python gradient_3d_nadir.py
    python gradient_3d_nadir.py --angles 0 45 80 --ls 225 --lt 14
"""
import argparse
import json
import os

import numpy as np
import plotly.graph_objects as go
import xarray as xr
from plotly.colors import sample_colorscale
from scipy.interpolate import RegularGridInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "data", "bext_arcadia.nc")
R_MARS = 3389.5e3          # m
Z_TOP = 1300.0             # m, top of the domain
# light red -> dark red
RED_SCALE = [[0.0, "#fde0dd"], [0.25, "#fcae91"], [0.5, "#fb6a4a"],
             [0.75, "#cb181d"], [1.0, "#67000d"]]
RAY_COLORS = ["#000000", "#08306b", "#08519c", "#2171b5", "#4292c6", "#00a651", "#9b30ff"]
PLOT_ID = "bext-box"


def parse_time(v):
    return None if v == "mean" else float(v)


def load_field(band, ls, lt):
    """beta(lat, lon, z) at one Ls / local time, or averaged ('mean' = None).
    The lowest MCD level (~4.5 m) is held constant down to z = 0."""
    b = xr.open_dataset(SRC)["bext_067um" if band == "vis" else "bext_9um"]
    b = b.mean("ls") if ls is None else b.sel(ls=ls, method="nearest")
    b = b.mean("localtime") if lt is None else b.sel(localtime=lt, method="nearest")
    b = b.transpose("lat", "lon", "height")
    zs = np.concatenate([[0.0], b.height.values])
    vals = np.concatenate([b.values[:, :, :1], b.values], axis=2)
    label = (f"Ls={'annual mean' if ls is None else float(b.ls)}, "
             f"LT={'diurnal mean' if lt is None else float(b.localtime)} h")
    return b.lat.values, b.lon.values, zs, vals, label


def trace_ray(interp, lat0, lon0, z0, nadir_deg, az_deg, n=2000):
    """Straight ray down from (lat0, lon0, z0) at nadir_deg off nadir (0 = straight
    down), heading az_deg (0 = N), to the surface. Returns the path and cumulative tau."""
    tn, az = np.radians(nadir_deg), np.radians(az_deg)
    z = np.linspace(z0, 0.0, n)
    s = (z0 - z) / np.cos(tn)                    # distance along the ray
    h = (z0 - z) * np.tan(tn)                    # horizontal distance
    lat = lat0 + np.degrees(h * np.cos(az) / R_MARS)
    lon = lon0 + np.degrees(h * np.sin(az) / (R_MARS * np.cos(np.radians(lat0))))
    beta = interp(np.column_stack([lat, lon, z]))
    tau_cum = np.concatenate([[0.0], np.cumsum(0.5 * (beta[1:] + beta[:-1]) * np.diff(s))])
    return dict(lat=lat, lon=lon, z=z, beta=beta, tau_cum=tau_cum, tau=tau_cum[-1])


def make_interp(lats, lons, zs, vals):
    """PCHIP interpolation of log(beta); returns beta in m^-1."""
    f = RegularGridInterpolator((lats, lons, zs), np.log(vals), method="pchip",
                                bounds_error=False, fill_value=None)
    return lambda pts: np.exp(f(pts))


def colorscale_for(values, mode, n=21):
    """Red colorscale on the value axis; 'rank' puts stops at percentiles."""
    if mode == "linear":
        return RED_SCALE
    lo, hi = values.min(), values.max()
    p = np.linspace(0, 1, n)
    pos = (np.quantile(values, p) - lo) / (hi - lo)
    pos[0], pos[-1] = 0.0, 1.0
    pos = np.maximum.accumulate(pos)
    cols = sample_colorscale(RED_SCALE, list(p))
    return [[float(a), c] for a, c in zip(pos, cols)]


def box_faces(glat, glon, gz, B, i0, i1, j0, j1, k0, k1):
    """Six faces of the sub-box [i0..i1]x[j0..j1]x[k0..k1] as (x, y, z, color) 2D arrays.
    Python twin of the JavaScript faces() below (used for the static PNG)."""
    I, J, K = slice(i0, i1 + 1), slice(j0, j1 + 1), slice(k0, k1 + 1)
    out = []
    for i in (i0, i1):                       # constant-latitude faces: rows z, cols lon
        Y, Z = np.meshgrid(glon[J], gz[K])
        out.append((np.full_like(Y, glat[i]), Y, Z, B[i, J, K].T))
    for j in (j0, j1):                       # constant-longitude faces: rows z, cols lat
        X, Z = np.meshgrid(glat[I], gz[K])
        out.append((X, np.full_like(X, glon[j]), Z, B[I, j, K].T))
    for k in (k0, k1):                       # constant-height faces: rows lat, cols lon
        Y, X = np.meshgrid(glon[J], glat[I])
        out.append((X, Y, np.full_like(X, gz[k]), B[I, J, k]))
    return out


JS = r"""
(function () {
  const D = __DATA__;
  const gd = document.getElementById('__PLOT__');
  const NI = D.lat.length, NJ = D.lon.length, NK = D.z.length;
  const b = (i, j, k) => D.beta[(i * NJ + j) * NK + k];
  const rng = (a, c) => { const r = []; for (let n = a; n <= c; n++) r.push(n); return r; };

  // state: cut index per axis and which end is cut away ('high' = far end)
  const S = { lat: { cut: NI - 1, from: 'high' }, lon: { cut: NJ - 1, from: 'high' },
              z: { cut: NK - 1, from: 'high' } };
  const N = { lat: NI, lon: NJ, z: NK };
  const AX = { lat: D.lat, lon: D.lon, z: D.z };
  const bounds = a => S[a].from === 'high' ? [0, S[a].cut] : [S[a].cut, N[a] - 1];

  function face(xs, ys, zs, cs) {
    return { x: xs, y: ys, z: zs, c: cs,
             t: cs.map(r => r.map(v => v.toFixed(4))) };
  }
  function faces() {
    const [i0, i1] = bounds('lat'), [j0, j1] = bounds('lon'), [k0, k1] = bounds('z');
    const I = rng(i0, i1), J = rng(j0, j1), K = rng(k0, k1), F = [];
    for (const i of [i0, i1]) F.push(face(
      K.map(() => J.map(() => D.lat[i])), K.map(() => J.map(j => D.lon[j])),
      K.map(k => J.map(() => D.z[k])), K.map(k => J.map(j => b(i, j, k)))));
    for (const j of [j0, j1]) F.push(face(
      K.map(() => I.map(i => D.lat[i])), K.map(() => I.map(() => D.lon[j])),
      K.map(k => I.map(() => D.z[k])), K.map(k => I.map(i => b(i, j, k)))));
    for (const k of [k0, k1]) F.push(face(
      I.map(i => J.map(() => D.lat[i])), I.map(() => J.map(j => D.lon[j])),
      I.map(() => J.map(() => D.z[k])), I.map(i => J.map(j => b(i, j, k)))));
    return F;
  }
  function redraw() {
    const F = faces();
    Plotly.restyle(gd, { x: F.map(f => f.x), y: F.map(f => f.y), z: F.map(f => f.z),
                         surfacecolor: F.map(f => f.c), text: F.map(f => f.t) },
                   [0, 1, 2, 3, 4, 5]);
    for (const a of ['lat', 'lon', 'z']) {
      const [lo, hi] = bounds(a);
      const u = a === 'z' ? ' m' : (a === 'lat' ? '°N' : '°E'), d = a === 'z' ? 0 : 2;
      document.getElementById('val-' + a).textContent =
        'showing ' + AX[a][lo].toFixed(d) + u + ' → ' + AX[a][hi].toFixed(d) + u;
      document.getElementById('btn-' + a).textContent =
        S[a].from === 'high' ? 'cutting from max side ⇄' : 'cutting from min side ⇄';
    }
  }

  // controls
  const box = document.createElement('div');
  box.style.cssText = 'font:14px sans-serif;max-width:1100px;margin:6px 0 0 70px;';
  const NAMES = { lat: 'Latitude', lon: 'Longitude', z: 'Height' };
  for (const a of ['lat', 'lon', 'z']) {
    const row = document.createElement('div');
    row.style.cssText = 'display:flex;align-items:center;gap:12px;margin:8px 0;';
    row.innerHTML =
      '<b style="width:90px">' + NAMES[a] + '</b>' +
      '<input id="sl-' + a + '" type="range" min="0" max="' + (N[a] - 1) + '" step="1" ' +
      'value="' + (N[a] - 1) + '" style="flex:1;accent-color:#cb181d">' +
      '<span id="val-' + a + '" style="width:230px"></span>' +
      '<button id="btn-' + a + '" style="width:170px"></button>';
    box.appendChild(row);
  }
  gd.parentNode.insertBefore(box, gd.nextSibling);
  for (const a of ['lat', 'lon', 'z']) {
    const sl = document.getElementById('sl-' + a);
    sl.addEventListener('input', () => {
      const v = +sl.value;
      S[a].cut = S[a].from === 'high' ? v : (N[a] - 1 - v);
      redraw();
    });
    document.getElementById('btn-' + a).addEventListener('click', () => {
      S[a].from = S[a].from === 'high' ? 'low' : 'high';
      sl.value = N[a] - 1;
      S[a].cut = S[a].from === 'high' ? N[a] - 1 : 0;
      redraw();
    });
  }

  // optional #cut=lat,lon,z in the URL (cuts the far ends)
  const m = location.hash.match(/cut=([-\d.]+),([-\d.]+),([-\d.]+)/);
  if (m) {
    ['lat', 'lon', 'z'].forEach((a, n) => {
      const v = +m[n + 1];
      let best = 0;
      AX[a].forEach((x, idx) => { if (Math.abs(x - v) < Math.abs(AX[a][best] - v)) best = idx; });
      S[a].cut = best;
      document.getElementById('sl-' + a).value = best;
    });
  }
  redraw();
})();
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, default=50.0, help="ray start latitude (deg N)")
    ap.add_argument("--lon", type=float, default=188.0, help="ray start longitude (deg E)")
    ap.add_argument("--z0", type=float, default=Z_TOP, help="ray start height (m)")
    ap.add_argument("--angles", type=float, nargs="+", default=[0.0, 10.0, 20.0, 30.0, 45.0, 60.0, 70.0],
                    help="off-nadir angles in deg, 0 = straight down (default 0 10 20 30 45 60 70)")
    ap.add_argument("--azimuth", type=float, default=0.0, help="ray heading (deg, 0=N, 90=E)")
    ap.add_argument("--ls", type=parse_time, default=None, help="solar longitude or 'mean'")
    ap.add_argument("--lt", type=parse_time, default=None, help="local time or 'mean'")
    ap.add_argument("--band", choices=["vis", "ir"], default="vis")
    ap.add_argument("--color", choices=["rank", "linear"], default="rank")
    ap.add_argument("--nlat", type=int, default=40, help="grid points along latitude")
    ap.add_argument("--nlon", type=int, default=50, help="grid points along longitude")
    ap.add_argument("--nz", type=int, default=53, help="grid points along height (53 = 25 m)")
    ap.add_argument("--out", default=os.path.join(HERE, "figures", "gradient_3d_nadir"))
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out), exist_ok=True)

    lats, lons, zs, vals, tlabel = load_field(args.band, args.ls, args.lt)
    interp = make_interp(lats, lons, zs, vals)

    glat = np.linspace(lats[0], lats[-1], args.nlat)
    glon = np.linspace(lons[0], lons[-1], args.nlon)
    gz = np.linspace(0.0, Z_TOP, args.nz)
    LA, LO, ZZ = np.meshgrid(glat, glon, gz, indexing="ij")
    B = interp(np.column_stack([LA.ravel(), LO.ravel(), ZZ.ravel()])).reshape(LA.shape) * 1e3
    band = "0.67 µm" if args.band == "vis" else "9 µm"
    cscale = colorscale_for(B.ravel(), args.color)
    cmin, cmax = float(B.min()), float(B.max())

    fig = go.Figure()
    for n, (x, y, z, c) in enumerate(box_faces(glat, glon, gz, B, 0, len(glat) - 1,
                                               0, len(glon) - 1, 0, len(gz) - 1)):
        fig.add_trace(go.Surface(
            x=x, y=y, z=z, surfacecolor=c, text=np.vectorize(lambda v: f"{v:.4f}")(c),
            colorscale=cscale, cmin=cmin, cmax=cmax, showscale=(n == 0),
            colorbar=dict(title=dict(text=f"β_ext {band}<br>(km⁻¹)"), x=-0.02, len=0.75),
            lighting=dict(ambient=0.95, diffuse=0.1, specular=0.0, fresnel=0.0),
            hovertemplate="lat %{x:.2f}°N<br>lon %{y:.2f}°E<br>z %{z:.0f} m<br>"
                          "β %{text} km⁻¹<extra></extra>",
            showlegend=False, name="β_ext"))

    print(f"Field: beta_ext at {band}, {tlabel}; grid {args.nlat}x{args.nlon}x{args.nz}")
    for i, ang in enumerate(args.angles):
        r = trace_ray(interp, args.lat, args.lon, args.z0, ang, args.azimuth)
        lab = f"θₙ = {ang:g}° off nadir"
        print(f"  {lab:>18}: tau = {r['tau']:.5f}")
        fig.add_trace(go.Scatter3d(
            x=r["lat"], y=r["lon"], z=r["z"], mode="lines",
            line=dict(color=RAY_COLORS[i % len(RAY_COLORS)], width=10),
            name=f"ray {lab}: τ = {r['tau']:.4f}",
            customdata=np.column_stack([r["beta"] * 1e3, r["tau_cum"]]),
            hovertemplate="z %{z:.0f} m<br>β %{customdata[0]:.4f} km⁻¹<br>"
                          "τ so far %{customdata[1]:.4f}<extra></extra>"))
    fig.add_trace(go.Scatter3d(x=[args.lat], y=[args.lon], z=[args.z0], mode="markers",
                               marker=dict(color="white", size=7,
                                           line=dict(color="black", width=2)),
                               name="ray start"))

    # pad 1% so box faces don't sit on the scene's clipping planes (speckling)
    pad = lambda a: [a[0] - 0.01 * (a[-1] - a[0]), a[-1] + 0.01 * (a[-1] - a[0])]  # noqa: E731
    fig.update_layout(
        title=dict(text=f"Dust extinction β_ext over Arcadia Planitia<br><sup>MCD v6.2, {band}, "
                        f"{tlabel}. Sliders below cut the box back along each axis.</sup>"),
        scene=dict(xaxis_title="latitude (°N)", yaxis_title="longitude (°E)",
                   zaxis_title="height above surface (m)",
                   xaxis=dict(range=pad(glat)), yaxis=dict(range=pad(glon)),
                   zaxis=dict(range=pad(gz)),
                   aspectmode="manual", aspectratio=dict(x=1, y=1.2, z=0.75),
                   camera=dict(eye=dict(x=1.5, y=-1.7, z=0.9))),
        legend=dict(x=0.72, y=0.98), uirevision="keep",
        width=1200, height=820, margin=dict(l=60, r=20, t=90, b=10))

    data = {"lat": np.round(glat, 4).tolist(), "lon": np.round(glon, 4).tolist(),
            "z": np.round(gz, 2).tolist(),
            "beta": [float(f"{v:.5g}") for v in B.ravel()]}
    js = JS.replace("__DATA__", json.dumps(data, separators=(",", ":"))).replace("__PLOT__", PLOT_ID)
    fig.write_html(args.out + ".html", include_plotlyjs="cdn", div_id=PLOT_ID, post_script=js)
    print(f"wrote {args.out}.html")
    try:
        fig.write_image(args.out + ".png", scale=1)
        print(f"wrote {args.out}.png")
    except Exception as e:
        print(f"(PNG skipped: {type(e).__name__}: {str(e).splitlines()[0]})")


if __name__ == "__main__":
    main()
