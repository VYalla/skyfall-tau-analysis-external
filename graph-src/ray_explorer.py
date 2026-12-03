#!/usr/bin/env python3
"""
Build ray_explorer.html: an interactive interface (copy of gradient_3d's solid
box) for tracing rays through the MCD dust extinction field and reading off tau.

In the page you can
  * set an exact bounding box (lat/lon/height min and max, typed or with two
    sliders per axis), so the box can be cut from both directions;
  * set a ray origin (lat, lon, height; or click a box face to pick it), an
    angle (below the horizon, or from nadir) and an azimuth, then trace it:
    tau = integral of beta_ext ds along the ray to the ground;
  * keep several rays, compare them in a table and in a tau-vs-height chart.

Ray geometry is a straight line over a spherical Mars (R = 3389.5 km), so very
shallow rays are handled correctly: below the horizon dip angle
(about 1.6 deg from 1300 m) a ray never reaches the ground and the page says so.
beta along the ray is trilinearly interpolated from a fine grid that was itself
PCHIP-interpolated (on log beta) from the MCD grid.

URL options for scripted use:  ray_explorer.html#box=la0,la1,lo0,lo1,z0,z1&ray=lat,lon,z,angle,az;...

Input : ../mcd-data/extinction-coeffient-profile/bext_arcadia.nc
Run inside the `mcd` conda env:  python ray_explorer.py [--ls 225 --lt 14] [--band ir]
"""
import argparse
import json
import os

import numpy as np
import plotly.graph_objects as go

from gradient_3d import box_faces, colorscale_for, make_interp
from ray_trace_tau import R_MARS, Z_TOP, load_field, parse_time

HERE = os.path.dirname(os.path.abspath(__file__))
PLOT_ID = "rx-plot"

JS = r"""
(function () {
  const C = __CONFIG__;
  const D = C.data, NI = D.lat.length, NJ = D.lon.length, NK = D.z.length;
  const gd = document.getElementById('__PLOT__');
  const RAD = Math.PI / 180, R = C.R, ZTOP = C.ztop;
  const COLORS = ['#0050ff', '#00a651', '#ff8c00', '#9b30ff', '#00b5c8', '#111111', '#e6007e'];
  const $ = id => document.getElementById(id);

  // ---------- field sampling: trilinear on the (non-uniform) fine grid ----------
  function locate(arr, v) {
    const n = arr.length;
    if (v <= arr[0]) return [0, 0];
    if (v >= arr[n - 1]) return [n - 2, 1];
    let lo = 0, hi = n - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (arr[m] <= v) lo = m; else hi = m; }
    return [lo, (v - arr[lo]) / (arr[lo + 1] - arr[lo])];
  }
  const B = (i, j, k) => D.beta[(i * NJ + j) * NK + k];
  function beta(lat, lon, z) {                       // km^-1
    const [i, a] = locate(D.lat, lat), [j, b] = locate(D.lon, lon), [k, c] = locate(D.z, z);
    let v = 0;
    for (let di = 0; di < 2; di++) for (let dj = 0; dj < 2; dj++) for (let dk = 0; dk < 2; dk++)
      v += (di ? a : 1 - a) * (dj ? b : 1 - b) * (dk ? c : 1 - c) * B(i + di, j + dj, k + dk);
    return v;
  }
  const inField = (lat, lon) => lat >= D.lat[0] - 1e-9 && lat <= D.lat[NI - 1] + 1e-9 &&
                                lon >= D.lon[0] - 1e-9 && lon <= D.lon[NJ - 1] + 1e-9;

  // ---------- box faces ----------
  const box = { lat: [D.lat[0], D.lat[NI - 1]], lon: [D.lon[0], D.lon[NJ - 1]], z: [0, ZTOP] };
  const LIM = { lat: [D.lat[0], D.lat[NI - 1]], lon: [D.lon[0], D.lon[NJ - 1]], z: [0, ZTOP] };
  function axisPts(arr, a, b) {
    const e = 1e-9 * (Math.abs(b) + 1);
    return [a, ...arr.filter(v => v > a + e && v < b - e), b];
  }
  function drawBox() {
    const LA = axisPts(D.lat, ...box.lat), LO = axisPts(D.lon, ...box.lon), Z = axisPts(D.z, ...box.z);
    const F = [];
    const mk = (X, Y, ZZ) => {
      const c = X.map((r, p) => r.map((x, q) => beta(x, Y[p][q], ZZ[p][q])));
      F.push({ x: X, y: Y, z: ZZ, c: c, t: c.map(r => r.map(v => v.toFixed(4))) });
    };
    for (const la of box.lat) mk(Z.map(() => LO.map(() => la)), Z.map(() => LO.slice()), Z.map(z => LO.map(() => z)));
    for (const lo of box.lon) mk(Z.map(() => LA.slice()), Z.map(() => LA.map(() => lo)), Z.map(z => LA.map(() => z)));
    for (const z of box.z) mk(LA.map(la => LO.map(() => la)), LA.map(() => LO.slice()), LA.map(() => LO.map(() => z)));
    Plotly.restyle(gd, { x: F.map(f => f.x), y: F.map(f => f.y), z: F.map(f => f.z),
                         surfacecolor: F.map(f => f.c), text: F.map(f => f.t) }, [0, 1, 2, 3, 4, 5]);
  }

  // ---------- ray tracing over a spherical Mars ----------
  function trace(lat0, lon0, z0, elevDeg, azDeg) {
    const th = elevDeg * RAD, al = azDeg * RAD, r0 = R + z0;
    const st = Math.sin(th), ct = Math.cos(th);
    // |P0 + s d| = R  ->  s^2 - 2 s r0 sin(th) + r0^2 - R^2 = 0
    const disc = r0 * r0 * st * st - (r0 * r0 - R * R);
    let sEnd, reason;
    if (disc >= 0 && st > 0) { sEnd = r0 * st - Math.sqrt(disc); reason = 'reached ground'; }
    else {
      const rt = R + ZTOP;
      sEnd = r0 * st + Math.sqrt(r0 * r0 * st * st - (r0 * r0 - rt * rt));
      reason = 'missed the ground (below horizon dip); stopped at ' + ZTOP + ' m';
    }
    const n = 4000, la1 = lat0 * RAD;
    const pts = [];
    for (let m = 0; m <= n; m++) {
      const s = sEnd * m / n;
      const px = s * ct * Math.sin(al), py = s * ct * Math.cos(al), pz = r0 - s * st;
      const rr = Math.hypot(px, py, pz);
      const h = Math.max(rr - R, 0);
      const phi = Math.atan2(Math.hypot(px, py), pz);          // central angle travelled
      const la2 = Math.asin(Math.sin(la1) * Math.cos(phi) + Math.cos(la1) * Math.sin(phi) * Math.cos(al));
      const lo2 = lon0 * RAD + Math.atan2(Math.sin(al) * Math.sin(phi) * Math.cos(la1),
                                          Math.cos(phi) - Math.sin(la1) * Math.sin(la2));
      pts.push({ s: s, h: h, lat: la2 / RAD, lon: lo2 / RAD, d: R * phi });
    }
    let tau = 0, out = false;
    pts[0].b = beta(pts[0].lat, pts[0].lon, pts[0].h); pts[0].tau = 0;
    for (let m = 1; m <= n; m++) {
      const p = pts[m];
      if (!inField(p.lat, p.lon)) { out = true; pts.length = m; break; }
      p.b = beta(p.lat, p.lon, p.h);
      tau += 0.5 * (p.b + pts[m - 1].b) * (p.s - pts[m - 1].s) / 1000;   // km^-1 * km
      p.tau = tau;
    }
    if (out) reason = 'left the data region; τ is partial';
    // vertical tau at the origin for comparison
    let tv = 0; const nv = 1000;
    for (let m = 1; m <= nv; m++) {
      const za = z0 * (m - 1) / nv, zb = z0 * m / nv;
      tv += 0.5 * (beta(lat0, lon0, za) + beta(lat0, lon0, zb)) * (zb - za) / 1000;
    }
    const last = pts[pts.length - 1];
    return { pts, tau, reason, tv, path: last.s / 1000, horiz: last.d / 1000,
             end: [last.lat, last.lon, last.h] };
  }

  // ---------- rays: plotting + table ----------
  const rays = [];
  const NSTATIC = 7;                     // 6 faces + origin marker
  function addRay(lat, lon, z0, ang, conv, az) {
    const elev = conv === 'horizon' ? ang : 90 - ang;
    if (!(elev > 0 && elev <= 90)) { alert('Angle must give an elevation between 0 and 90°'); return; }
    if (!inField(lat, lon)) { status('Origin must be inside lat ' + LIM.lat.map(v => v.toFixed(2)).join('–') + ', lon ' + LIM.lon.map(v => v.toFixed(2)).join('–')); return; }
    if (!(z0 > 0 && z0 <= ZTOP)) { status('Origin height must be in (0, ' + ZTOP + '] m'); return; }
    const r = trace(lat, lon, z0, elev, az);
    const col = COLORS[rays.length % COLORS.length];
    r.meta = { lat, lon, z0, ang, conv, az, elev, col, n: rays.length + 1 };
    rays.push(r);
    const P = r.pts.filter((_, m) => m % 20 === 0 || m === r.pts.length - 1);
    Plotly.addTraces(gd, [{
      type: 'scatter3d', mode: 'lines', x: P.map(p => p.lat), y: P.map(p => p.lon), z: P.map(p => p.h),
      line: { color: col, width: 9 }, name: '#' + r.meta.n + ' τ = ' + r.tau.toFixed(4),
      customdata: P.map(p => [p.b, p.tau]),
      hovertemplate: 'z %{z:.0f} m<br>β %{customdata[0]:.4f} km⁻¹<br>τ so far %{customdata[1]:.4f}<extra>#' + r.meta.n + '</extra>'
    }, {
      type: 'scatter3d', mode: 'markers', x: [r.end[0]], y: [r.end[1]], z: [r.end[2]],
      marker: { color: col, size: 4, symbol: 'x' }, showlegend: false, hoverinfo: 'skip'
    }]);
    Plotly.addTraces('rx-tau', [{
      type: 'scatter', mode: 'lines', x: r.pts.map(p => p.tau), y: r.pts.map(p => p.h),
      line: { color: col, width: 2.5 }, name: '#' + r.meta.n
    }]);
    renderTable();
    status('Ray #' + r.meta.n + ': τ = ' + r.tau.toFixed(4) + ' (' + r.reason + ')');
  }
  function renderTable() {
    const rows = rays.map(r => {
      const m = r.meta;
      return '<tr><td style="color:' + m.col + ';font-weight:bold">#' + m.n + '</td>' +
        '<td>' + m.lat.toFixed(2) + '°N, ' + m.lon.toFixed(2) + '°E, ' + m.z0.toFixed(0) + ' m</td>' +
        '<td>' + m.ang + '° ' + (m.conv === 'horizon' ? 'below horizon' : 'from nadir') + '</td>' +
        '<td>' + m.az + '°</td><td class="tau"><b>' + r.tau.toFixed(4) + '</b></td>' +
        '<td>' + r.path.toFixed(2) + '</td><td>' + r.horiz.toFixed(2) + '</td>' +
        '<td>' + r.end[0].toFixed(3) + '°N, ' + r.end[1].toFixed(3) + '°E</td>' +
        '<td>' + r.tv.toFixed(4) + '</td><td>' + (r.tv / Math.sin(m.elev * RAD)).toFixed(4) + '</td>' +
        '<td>' + r.reason + '</td></tr>';
    }).join('');
    $('rx-rows').innerHTML = rows || '<tr><td colspan="11" style="color:#888">No rays yet</td></tr>';
  }
  function clearRays() {
    const n = gd.data.length - NSTATIC;
    if (n > 0) Plotly.deleteTraces(gd, Array.from({ length: n }, (_, m) => NSTATIC + m));
    const t = document.getElementById('rx-tau');
    if (t.data.length) Plotly.deleteTraces('rx-tau', Array.from({ length: t.data.length }, (_, m) => m));
    rays.length = 0; renderTable(); status('Cleared');
  }
  const status = msg => { $('rx-status').textContent = msg; };
  function updateOrigin() {
    Plotly.restyle(gd, { x: [[+$('o-lat').value]], y: [[+$('o-lon').value]], z: [[+$('o-z').value]] }, [6]);
  }

  // ---------- controls ----------
  const NAMES = { lat: ['Latitude', '°N', 2], lon: ['Longitude', '°E', 2], z: ['Height', 'm', 0] };
  let html = '<div class="rx-panel"><h3>Bounding box <small>(type exact values or drag; both ends can be cut)</small></h3>';
  for (const a of ['lat', 'lon', 'z']) {
    const [nm, u] = NAMES[a], step = (LIM[a][1] - LIM[a][0]) / 1000;
    html += '<div class="rx-row"><b>' + nm + '</b>' +
      '<input id="n0-' + a + '" type="number" step="any" value="' + LIM[a][0] + '"> ' +
      '<div class="rx-sl"><input id="s0-' + a + '" type="range" min="' + LIM[a][0] + '" max="' + LIM[a][1] + '" step="' + step + '" value="' + LIM[a][0] + '">' +
      '<input id="s1-' + a + '" type="range" min="' + LIM[a][0] + '" max="' + LIM[a][1] + '" step="' + step + '" value="' + LIM[a][1] + '"></div>' +
      '<input id="n1-' + a + '" type="number" step="any" value="' + LIM[a][1] + '"> <span>' + u + '</span></div>';
  }
  html += '<div class="rx-row"><b>Box opacity</b><input id="b-op" type="range" min="0.1" max="1" step="0.05" value="1" style="width:200px;accent-color:#cb181d"> <span>(lower it to see rays inside the box)</span></div>' +
          '<button id="b-reset">Reset box</button></div>';
  html += '<div class="rx-panel"><h3>Ray <small>(or click a box face to set the origin)</small></h3><div class="rx-ray">' +
    '<label>Origin lat (°N)<input id="o-lat" type="number" step="any" value="' + C.ray[0] + '"></label>' +
    '<label>Origin lon (°E)<input id="o-lon" type="number" step="any" value="' + C.ray[1] + '"></label>' +
    '<label>Origin height (m)<input id="o-z" type="number" step="any" value="' + C.ray[2] + '"></label>' +
    '<label>Angle (°)<input id="o-ang" type="number" step="any" value="10"></label>' +
    '<label>Measured<select id="o-conv"><option value="horizon">below horizon</option><option value="nadir">from nadir</option></select></label>' +
    '<label>Azimuth (° from N)<input id="o-az" type="number" step="any" value="0"></label>' +
    '<button id="b-trace" class="primary">Trace ray</button><button id="b-clear">Clear rays</button></div>' +
    '<div id="rx-status"></div>' +
    '<table class="rx-table"><thead><tr><th></th><th>origin</th><th>angle</th><th>azimuth</th><th>τ (slant)</th>' +
    '<th>path (km)</th><th>horiz. (km)</th><th>ground point</th><th>τ vertical at origin</th><th>τ_vert / sin(elev)</th><th>note</th></tr></thead>' +
    '<tbody id="rx-rows"></tbody></table>' +
    '<div id="rx-tau" style="width:100%;max-width:900px;height:340px"></div></div>';
  const wrap = document.createElement('div');
  wrap.innerHTML = '<style>' +
    '.rx-panel{font:14px sans-serif;max-width:1200px;margin:10px 0 10px 60px;padding:10px 14px;border:1px solid #ddd;border-radius:8px}' +
    '.rx-panel h3{margin:2px 0 8px;font-size:15px}.rx-panel small{font-weight:normal;color:#666}' +
    '.rx-row{display:flex;align-items:center;gap:10px;margin:6px 0}.rx-row b{width:80px}' +
    '.rx-row input[type=number]{width:90px}.rx-sl{position:relative;flex:1;height:24px}' +
    '.rx-sl input{position:absolute;left:0;width:100%;pointer-events:none;background:none;accent-color:#cb181d}' +
    '.rx-sl input::-webkit-slider-thumb{pointer-events:auto}.rx-sl input::-moz-range-thumb{pointer-events:auto}' +
    '.rx-ray{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end}.rx-ray label{display:flex;flex-direction:column;font-size:12px;color:#444}' +
    '.rx-ray input,.rx-ray select{width:110px;font-size:14px}button{font-size:14px;padding:4px 10px}button.primary{background:#cb181d;color:#fff;border:0;border-radius:4px}' +
    '#rx-status{margin:8px 0;color:#333}.rx-table{border-collapse:collapse;font-size:13px;margin:6px 0}' +
    '.rx-table th,.rx-table td{border-bottom:1px solid #eee;padding:4px 8px;text-align:left}.rx-table td.tau{font-size:15px}' +
    '</style>' + html;
  gd.parentNode.insertBefore(wrap, gd.nextSibling);

  function setBox(a, lo, hi, from) {
    lo = Math.max(LIM[a][0], Math.min(lo, LIM[a][1])); hi = Math.max(LIM[a][0], Math.min(hi, LIM[a][1]));
    const gap = (LIM[a][1] - LIM[a][0]) / 500;
    if (hi - lo < gap) { if (from === 1) lo = hi - gap; else hi = lo + gap; }
    box[a] = [lo, hi];
    $('n0-' + a).value = +lo.toFixed(4); $('n1-' + a).value = +hi.toFixed(4);
    $('s0-' + a).value = lo; $('s1-' + a).value = hi;
  }
  for (const a of ['lat', 'lon', 'z']) {
    $('s0-' + a).addEventListener('input', () => { setBox(a, +$('s0-' + a).value, box[a][1], 0); drawBox(); });
    $('s1-' + a).addEventListener('input', () => { setBox(a, box[a][0], +$('s1-' + a).value, 1); drawBox(); });
    $('n0-' + a).addEventListener('change', () => { setBox(a, +$('n0-' + a).value, box[a][1], 0); drawBox(); });
    $('n1-' + a).addEventListener('change', () => { setBox(a, box[a][0], +$('n1-' + a).value, 1); drawBox(); });
  }
  $('b-reset').addEventListener('click', () => { for (const a of ['lat', 'lon', 'z']) setBox(a, LIM[a][0], LIM[a][1]); drawBox(); });
  $('b-trace').addEventListener('click', () => addRay(+$('o-lat').value, +$('o-lon').value, +$('o-z').value,
                                                      +$('o-ang').value, $('o-conv').value, +$('o-az').value));
  $('b-clear').addEventListener('click', clearRays);
  $('b-op').addEventListener('input', () => Plotly.restyle(gd, { opacity: +$('b-op').value }, [0, 1, 2, 3, 4, 5]));
  for (const id of ['o-lat', 'o-lon', 'o-z']) $(id).addEventListener('change', updateOrigin);
  gd.on('plotly_click', e => {
    const p = e.points && e.points[0];
    if (!p || p.curveNumber > 5) return;
    $('o-lat').value = +p.x.toFixed(3); $('o-lon').value = +p.y.toFixed(3);
    $('o-z').value = Math.max(1, +p.z.toFixed(0)); updateOrigin();
    status('Origin set from click: ' + p.x.toFixed(3) + '°N, ' + p.y.toFixed(3) + '°E, ' + p.z.toFixed(0) + ' m');
  });

  Plotly.newPlot('rx-tau', [], {
    title: { text: 'τ accumulated along each ray', font: { size: 14 } },
    xaxis: { title: 'τ from origin' }, yaxis: { title: 'height (m)', range: [0, ZTOP] },
    margin: { l: 60, r: 20, t: 40, b: 50 }, legend: { x: 1, xanchor: 'right', y: 1 }
  }, { displaylogo: false });

  // ---------- URL hash (scripted use) ----------
  const h = location.hash.slice(1);
  const mb = h.match(/box=([^&]+)/);
  if (mb) {
    const v = mb[1].split(',').map(Number);
    setBox('lat', v[0], v[1]); setBox('lon', v[2], v[3]); setBox('z', v[4], v[5]);
  }
  drawBox(); renderTable(); updateOrigin();
  const mr = h.match(/ray=([^&]+)/);
  if (mr) for (const s of mr[1].split(';')) {
    const v = s.split(',').map(Number);
    addRay(v[0], v[1], v[2], v[3], 'horizon', v[4] || 0);
  }
})();
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ls", type=parse_time, default=None, help="solar longitude or 'mean'")
    ap.add_argument("--lt", type=parse_time, default=None, help="local time or 'mean'")
    ap.add_argument("--band", choices=["vis", "ir"], default="vis")
    ap.add_argument("--color", choices=["rank", "linear"], default="rank")
    ap.add_argument("--nlat", type=int, default=40)
    ap.add_argument("--nlon", type=int, default=50)
    ap.add_argument("--out", default=os.path.join(HERE, "ray_explorer.html"))
    args = ap.parse_args()

    lats, lons, zs, vals, tlabel = load_field(args.band, args.ls, args.lt)
    interp = make_interp(lats, lons, zs, vals)
    glat = np.linspace(lats[0], lats[-1], args.nlat)
    glon = np.linspace(lons[0], lons[-1], args.nlon)
    # denser near the ground, where beta changes fastest
    gz = np.unique(np.concatenate([np.arange(0, 100, 5.0), np.arange(100, Z_TOP + 1, 25.0)]))
    LA, LO, ZZ = np.meshgrid(glat, glon, gz, indexing="ij")
    B = interp(np.column_stack([LA.ravel(), LO.ravel(), ZZ.ravel()])).reshape(LA.shape) * 1e3
    band = "0.67 µm" if args.band == "vis" else "9 µm"
    cscale = colorscale_for(B.ravel(), args.color)

    fig = go.Figure()
    for n, (x, y, z, c) in enumerate(box_faces(glat, glon, gz, B, 0, len(glat) - 1,
                                               0, len(glon) - 1, 0, len(gz) - 1)):
        fig.add_trace(go.Surface(
            x=x, y=y, z=z, surfacecolor=c, colorscale=cscale,
            cmin=float(B.min()), cmax=float(B.max()), showscale=(n == 0),
            colorbar=dict(title=dict(text=f"β_ext {band}<br>(km⁻¹)"), x=-0.02, len=0.75),
            lighting=dict(ambient=0.95, diffuse=0.1, specular=0.0, fresnel=0.0),
            hovertemplate="lat %{x:.2f}°N<br>lon %{y:.2f}°E<br>z %{z:.0f} m<br>"
                          "β %{text} km⁻¹<extra></extra>",
            showlegend=False, name="β_ext"))
    fig.add_trace(go.Scatter3d(x=[50.0], y=[188.0], z=[Z_TOP], mode="markers", name="ray origin",
                               marker=dict(color="white", size=7,
                                           line=dict(color="black", width=2))))
    pad = lambda a: [a[0] - 0.01 * (a[-1] - a[0]), a[-1] + 0.01 * (a[-1] - a[0])]  # noqa: E731
    fig.update_layout(
        title=dict(text=f"Ray explorer: dust extinction β_ext over Arcadia Planitia<br><sup>MCD v6.2 "
                        f"climatology, {band}, {tlabel}. Set the box and rays in the panels below.</sup>"),
        scene=dict(xaxis_title="latitude (°N)", yaxis_title="longitude (°E)",
                   zaxis_title="height above surface (m)",
                   xaxis=dict(range=pad(glat)), yaxis=dict(range=pad(glon)), zaxis=dict(range=pad(gz)),
                   aspectmode="manual", aspectratio=dict(x=1, y=1.2, z=0.75),
                   camera=dict(eye=dict(x=1.5, y=-1.7, z=0.9))),
        legend=dict(x=0.75, y=0.98), uirevision="keep",
        width=1200, height=780, margin=dict(l=60, r=20, t=90, b=10))

    config = {
        "data": {"lat": np.round(glat, 5).tolist(), "lon": np.round(glon, 5).tolist(),
                 "z": gz.tolist(), "beta": [float(f"{v:.5g}") for v in B.ravel()]},
        "R": R_MARS, "ztop": Z_TOP, "ray": [50.0, 188.0, Z_TOP],
    }
    js = JS.replace("__CONFIG__", json.dumps(config, separators=(",", ":"))).replace("__PLOT__", PLOT_ID)
    fig.write_html(args.out, include_plotlyjs="cdn", div_id=PLOT_ID, post_script=js,
                   config={"displaylogo": False})
    print(f"Field: {band}, {tlabel}; grid {len(glat)}x{len(glon)}x{len(gz)}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
