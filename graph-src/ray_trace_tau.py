#!/usr/bin/env python3
"""
Slant-path dust optical depth over Arcadia Planitia by ray tracing through the
MCD-derived extinction field beta_ext(lat, lon, z), plus a 3D graph of the
field with the rays drawn on it (spec: graph.txt).

    tau = integral of beta_ext ds along the ray, from the start point down to
          the surface.  For a straight ray at angle theta below the horizontal,
          ds = dz / sin(theta), so tau_slant = (1/sin theta) * integral beta dz
          (exactly, if beta varied only with height).

Input : ../mcd-data/extinction-coeffient-profile/bext_arcadia.nc
Output: rays_3d.html (interactive), rays_3d.png (if kaleido works), printed tau table

Run inside the `mcd` conda env, e.g.
    python ray_trace_tau.py
    python ray_trace_tau.py --ls 225 --lt 14 --lat 45 --lon 200 --azimuth 90
    python ray_trace_tau.py --angles 10 30 60 --angle-from nadir
"""
import argparse
import os

import numpy as np
import plotly.graph_objects as go
import xarray as xr
from plotly.subplots import make_subplots
from scipy.interpolate import RegularGridInterpolator

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "mcd-data", "extinction-coeffient-profile", "bext_arcadia.nc")
R_MARS = 3389.5e3          # m, mean radius
Z_TOP = 1300.0             # m, top of the domain (range-values.txt)
RAY_COLORS = ["#ff2d55", "#00c2ff", "#ffd60a", "#30d158", "#bf5af2"]


def parse_time(v):
    return None if v == "mean" else float(v)


def load_field(band, ls, lt):
    ds = xr.open_dataset(SRC)
    b = ds["bext_067um" if band == "vis" else "bext_9um"]
    b = b.mean("ls") if ls is None else b.sel(ls=ls, method="nearest")
    b = b.mean("localtime") if lt is None else b.sel(localtime=lt, method="nearest")
    b = b.transpose("lat", "lon", "height")
    lats, lons, zs = b.lat.values, b.lon.values, b.height.values
    vals = b.values
    # Lowest MCD level is ~4.5 m: hold that value constant down to z = 0
    zs = np.concatenate([[0.0], zs])
    vals = np.concatenate([vals[:, :, :1], vals], axis=2)
    label = (f"Ls={'annual mean' if ls is None else float(b.ls)}, "
             f"LT={'diurnal mean' if lt is None else float(b.localtime)} h")
    return lats, lons, zs, vals, label


def trace_ray(interp, lat0, lon0, z0, elev_deg, az_deg, n=2000):
    """Straight ray from (lat0, lon0, z0) going down at elev_deg below horizontal
    with compass azimuth az_deg, until z = 0. Returns path and cumulative tau."""
    el = np.radians(elev_deg)
    az = np.radians(az_deg)
    z = np.linspace(z0, 0.0, n)
    s = (z0 - z) / np.sin(el)                    # distance along ray (m)
    h = (z0 - z) / np.tan(el)                    # horizontal distance (m)
    lat = lat0 + np.degrees(h * np.cos(az) / R_MARS)
    lon = lon0 + np.degrees(h * np.sin(az) / (R_MARS * np.cos(np.radians(lat0))))
    beta = interp(np.column_stack([lat, lon, z]))
    tau_cum = np.concatenate([[0.0], np.cumsum(0.5 * (beta[1:] + beta[:-1]) * np.diff(s))])
    return dict(lat=lat, lon=lon, z=z, s=s, h=h, beta=beta, tau_cum=tau_cum, tau=tau_cum[-1])


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, default=50.0, help="start latitude (deg N)")
    ap.add_argument("--lon", type=float, default=188.0, help="start longitude (deg E)")
    ap.add_argument("--z0", type=float, default=Z_TOP, help="start height above surface (m)")
    ap.add_argument("--angles", type=float, nargs="+", default=[10.0, 30.0],
                    help="ray angles in deg (default 10 30)")
    ap.add_argument("--angle-from", choices=["horizon", "nadir"], default="horizon",
                    help="angles measured below the horizontal (default) or from straight down")
    ap.add_argument("--azimuth", type=float, default=0.0,
                    help="compass direction the ray heads (deg, 0=N, 90=E)")
    ap.add_argument("--ls", type=parse_time, default=None, help="solar longitude (deg) or 'mean'")
    ap.add_argument("--lt", type=parse_time, default=None, help="local time (h) or 'mean'")
    ap.add_argument("--band", choices=["vis", "ir"], default="vis",
                    help="vis = 0.67 um (default), ir = 9 um")
    ap.add_argument("--out", default=os.path.join(HERE, "rays_3d"))
    args = ap.parse_args()

    lats, lons, zs, vals, tlabel = load_field(args.band, args.ls, args.lt)
    if not (lats[0] <= args.lat <= lats[-1] and lons[0] <= args.lon <= lons[-1]):
        raise SystemExit(f"start point must be inside the data grid: lat {lats[0]}..{lats[-1]}, "
                         f"lon {lons[0]}..{lons[-1]}")
    if not 0 < args.z0 <= Z_TOP:
        raise SystemExit(f"--z0 must be in (0, {Z_TOP}]")
    interp = RegularGridInterpolator((lats, lons, zs), vals, bounds_error=False, fill_value=None)

    # vertical reference column at the start point
    zcol = np.linspace(args.z0, 0.0, 2000)
    bcol = interp(np.column_stack([np.full_like(zcol, args.lat), np.full_like(zcol, args.lon), zcol]))
    tau_vert = np.trapezoid(bcol[::-1], zcol[::-1])

    band = "0.67 µm" if args.band == "vis" else "9 µm"
    print(f"Field: beta_ext at {band}, {tlabel}")
    print(f"Start: lat {args.lat}°, lon {args.lon}°E, z0 {args.z0:.0f} m, azimuth {args.azimuth}°")
    print(f"Vertical tau (surface -> z0) at start: {tau_vert:.5f}\n")
    print(f"{'angle':>14} {'elev':>6} {'path (km)':>10} {'horiz (km)':>11} {'tau_slant':>10} "
          f"{'tau_vert/sin':>13}")
    rays = []
    for ang in args.angles:
        elev = ang if args.angle_from == "horizon" else 90.0 - ang
        if not 0 < elev <= 90:
            raise SystemExit(f"angle {ang} gives elevation {elev}; must be in (0, 90]")
        r = trace_ray(interp, args.lat, args.lon, args.z0, elev, args.azimuth)
        r["label"] = f"{ang:g}° {'below horizon' if args.angle_from == 'horizon' else 'from nadir'}"
        rays.append(r)
        print(f"{r['label']:>14} {elev:6.1f} {r['s'][-1]/1e3:10.2f} {r['h'][-1]/1e3:11.2f} "
              f"{r['tau']:10.5f} {tau_vert/np.sin(np.radians(elev)):13.5f}")

    # ---------------- figure ----------------
    # Left: whole region (lat, lon, z). Rays only move a few km sideways while
    # the region spans ~2000 km, so top-right repeats them in a zoomed box (km).
    fig = make_subplots(
        rows=2, cols=2, column_widths=[0.6, 0.4], row_heights=[0.6, 0.4],
        specs=[[{"type": "scene", "rowspan": 2}, {"type": "scene"}], [None, {"type": "xy"}]],
        subplot_titles=("Whole region", "Zoom on rays (km from start)",
                        "Cumulative τ along each ray"),
        horizontal_spacing=0.04, vertical_spacing=0.08)

    def volume(x, y, z, v, scene_row, scene_col, hover):
        fig.add_trace(go.Volume(
            x=x.ravel(), y=y.ravel(), z=z.ravel(), value=v.ravel(), coloraxis="coloraxis",
            opacity=0.12, surface_count=18, hovertemplate=hover, name="β_ext", showlegend=False),
            row=scene_row, col=scene_col)

    # whole-region extinction field on a regular grid
    glat = np.linspace(lats[0], lats[-1], 36)
    glon = np.linspace(lons[0], lons[-1], 48)
    gz = np.linspace(0, Z_TOP, 40)
    LA, LO, ZZ = np.meshgrid(glat, glon, gz, indexing="ij")
    V = interp(np.column_stack([LA.ravel(), LO.ravel(), ZZ.ravel()])) * 1e3   # km^-1
    volume(LA, LO, ZZ, V, 1, 1, "lat %{x:.2f}°<br>lon %{y:.2f}°E<br>z %{z:.0f} m<br>"
                                "β %{value:.4f} km⁻¹<extra></extra>")

    # zoomed field: local north/east km around the start point
    half = max(r["h"][-1] for r in rays) / 1e3 * 1.15 + 0.5
    gn = np.linspace(-half, half, 24)
    ge = np.linspace(-half, half, 24)
    NN, EE, ZZz = np.meshgrid(gn, ge, gz, indexing="ij")
    zlat = args.lat + np.degrees(NN * 1e3 / R_MARS)
    zlon = args.lon + np.degrees(EE * 1e3 / (R_MARS * np.cos(np.radians(args.lat))))
    Vz = interp(np.column_stack([zlat.ravel(), zlon.ravel(), ZZz.ravel()])) * 1e3
    volume(NN, EE, ZZz, Vz, 1, 2, "north %{x:.2f} km<br>east %{y:.2f} km<br>z %{z:.0f} m<br>"
                                  "β %{value:.4f} km⁻¹<extra></extra>")

    az = np.radians(args.azimuth)
    for i, r in enumerate(rays):
        c = RAY_COLORS[i % len(RAY_COLORS)]
        name = f"{r['label']}: τ = {r['tau']:.4f}"
        cd = np.column_stack([r["beta"] * 1e3, r["tau_cum"]])
        hov = ("z %{z:.0f} m<br>β %{customdata[0]:.4f} km⁻¹<br>"
               "τ so far %{customdata[1]:.4f}<extra></extra>")
        fig.add_trace(go.Scatter3d(x=r["lat"], y=r["lon"], z=r["z"], mode="lines",
                                   line=dict(color=c, width=9), name=name, legendgroup=name,
                                   customdata=cd, hovertemplate=hov), row=1, col=1)
        north, east = r["h"] / 1e3 * np.cos(az), r["h"] / 1e3 * np.sin(az)
        fig.add_trace(go.Scatter3d(x=north, y=east, z=r["z"], mode="lines",
                                   line=dict(color=c, width=9), showlegend=False,
                                   legendgroup=name, customdata=cd, hovertemplate=hov),
                      row=1, col=2)
        fig.add_trace(go.Scatter3d(x=[north[-1]], y=[east[-1]], z=[0], mode="markers",
                                   marker=dict(color=c, size=5, symbol="x"), showlegend=False,
                                   legendgroup=name, hoverinfo="skip"), row=1, col=2)
        fig.add_trace(go.Scatter(x=r["tau_cum"], y=r["z"], mode="lines", line=dict(color=c, width=3),
                                 showlegend=False, legendgroup=name), row=2, col=2)
    start = dict(mode="markers", marker=dict(color="white", size=6, line=dict(color="black", width=2)))
    fig.add_trace(go.Scatter3d(x=[args.lat], y=[args.lon], z=[args.z0], name="ray start",
                               **start), row=1, col=1)
    fig.add_trace(go.Scatter3d(x=[0], y=[0], z=[args.z0], showlegend=False, **start), row=1, col=2)

    fig.update_xaxes(title_text="τ from start (along the ray)", row=2, col=2)
    fig.update_yaxes(title_text="height (m)", range=[0, Z_TOP], row=2, col=2)
    fig.update_layout(
        title=dict(text=f"Dust extinction over Arcadia Planitia (MCD v6.2, {band}, {tlabel})<br>"
                        f"<sup>Rays from {args.lat}°N {args.lon}°E, {args.z0:.0f} m, azimuth "
                        f"{args.azimuth}°, vertical τ at start = {tau_vert:.4f}</sup>"),
        coloraxis=dict(colorscale="Viridis", cmin=float(V.min()), cmax=float(V.max()),
                       colorbar=dict(title=dict(text=f"β_ext<br>{band}<br>(km⁻¹)"),
                                     x=-0.03, y=0.45, len=0.7)),
        scene=dict(xaxis_title="latitude (°N)", yaxis_title="longitude (°E)",
                   zaxis_title="height above surface (m)", zaxis=dict(range=[0, Z_TOP]),
                   aspectmode="manual", aspectratio=dict(x=1, y=1.2, z=0.7),
                   camera=dict(eye=dict(x=1.6, y=-1.6, z=0.9))),
        scene2=dict(xaxis_title="north (km)", yaxis_title="east (km)", zaxis_title="height (m)",
                    zaxis=dict(range=[0, Z_TOP]), aspectmode="manual",
                    aspectratio=dict(x=1, y=1, z=0.8), camera=dict(eye=dict(x=0.3, y=-2.0, z=0.4))),
        legend=dict(orientation="h", x=0.0, y=-0.02, xanchor="left", yanchor="top"),
        width=1500, height=900, margin=dict(l=60, r=20, t=90, b=60))

    html = args.out + ".html"
    fig.write_html(html, include_plotlyjs="cdn")
    print(f"\nwrote {html}")
    try:
        fig.write_image(args.out + ".png", scale=1)
        print(f"wrote {args.out}.png")
    except Exception as e:  # kaleido needs a Chrome install
        print(f"(PNG skipped: {type(e).__name__}: {str(e).splitlines()[0]})")


if __name__ == "__main__":
    main()
