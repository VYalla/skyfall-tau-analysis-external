# Nadir-relative versions of the plots

These are the 3D graph, Fig 1 and Fig 6 from the main package, redrawn with
the **off-nadir angle θₙ**. θₙ = 0° points straight down and θₙ = 90° is
horizontal. It relates to the angle θ below the horizontal used elsewhere by
θₙ = 90° − θ, so sin θ = cos θₙ and cos θ = sin θₙ. Every plot also shows the
old angle on a top axis, so you can compare directly.

## Formulation

Flat (plane-parallel) Mars:

```
τ(θₙ, z₀) = (1 / cos θₙ) ∫₀^z₀ β_ext(h) dh = τ_vert / cos θₙ
```

Spherical Mars (R = 3389.5 km), which is what the scripts compute:

```
τ(θₙ, z₀) = ∫₀^z₀ β_ext(h) (R+h) dh / √((R+h)² − (R+z₀)² sin²θₙ)
```

The ray's closest approach to Mars' centre is b = (R+z₀) sin θₙ. At θₙ = 0
it is zero, meaning the ray points straight at the centre.

## Angles of interest: θₙ = 0°, 10°, 20°, 30°, 45°, 60°, 70°

The plots cover 0–75° and mark these angles. All values are at 0.67 µm.

**τ from the mean field at 50°N 188°E** (`fig1_tau_nadir_altitude_selected.csv`):

| θₙ | Below horizontal | 1/cos θₙ | z₀ = 100 m | 300 m | 500 m | 800 m | 1000 m | 1300 m |
|---|---|---|---|---|---|---|---|---|
| 0° | 90° | 1.000 | 0.0063 | 0.0170 | 0.0269 | 0.0410 | 0.0500 | **0.0632** |
| 10° | 80° | 1.015 | 0.0064 | 0.0172 | 0.0273 | 0.0416 | 0.0508 | **0.0641** |
| 20° | 70° | 1.064 | 0.0067 | 0.0181 | 0.0286 | 0.0436 | 0.0532 | **0.0672** |
| 30° | 60° | 1.155 | 0.0073 | 0.0196 | 0.0310 | 0.0473 | 0.0578 | **0.0729** |
| 45° | 45° | 1.414 | 0.0089 | 0.0240 | 0.0380 | 0.0579 | 0.0708 | **0.0893** |
| 60° | 30° | 2.000 | 0.0126 | 0.0339 | 0.0537 | 0.0820 | 0.1001 | **0.1264** |
| 70° | 20° | 2.924 | 0.0185 | 0.0496 | 0.0786 | 0.1199 | 0.1464 | **0.1850** |

**τ from 1300 m over all 55,296 locations, seasons and times**
(`fig6_tau_selected_angles.csv`, which also has z₀ = 100–1000 m):

| θₙ | Exponential profile: min / mean / max | MCD profile: min / mean / max |
|---|---|---|
| 0° | 0.018 / 0.063 / 0.145 | 0.018 / 0.063 / 0.147 |
| 10° | 0.018 / 0.064 / 0.147 | 0.018 / 0.064 / 0.149 |
| 20° | 0.019 / 0.067 / 0.154 | 0.019 / 0.067 / 0.156 |
| 30° | 0.021 / 0.073 / 0.167 | 0.021 / 0.073 / 0.170 |
| 45° | 0.025 / 0.089 / 0.205 | 0.025 / 0.090 / 0.208 |
| 60° | 0.036 / 0.126 / 0.290 | 0.036 / 0.127 / 0.294 |
| 70° | 0.052 / 0.185 / 0.424 | 0.052 / 0.185 / 0.430 |

At every angle the maximum comes from the same column: Ls 225°, 08:00 local
time, 37.5°N 180°E.

**Worst case per angle** (`max_tau_per_angle.py`, figures `max_tau_XXdeg.png`).
These are τ values in the single dustiest column (Ls 225°, 08:00, 37.5°N
180°E), against starting height. The mean and 95th percentile are over all
55,296 cases, from 1300 m.

| θₙ | z₀ = 100 m | 300 m | 500 m | 800 m | 1000 m | 1300 m | Mean, 1300 m | 95th pct, 1300 m |
|---|---|---|---|---|---|---|---|---|
| 0° | 0.021 | 0.050 | 0.072 | 0.101 | 0.120 | **0.147** | 0.063 | 0.095 |
| 10° | 0.022 | 0.051 | 0.073 | 0.103 | 0.122 | **0.149** | 0.064 | 0.097 |
| 20° | 0.023 | 0.054 | 0.077 | 0.108 | 0.128 | **0.156** | 0.067 | 0.101 |
| 30° | 0.025 | 0.058 | 0.084 | 0.117 | 0.138 | **0.170** | 0.073 | 0.110 |
| 45° | 0.030 | 0.071 | 0.102 | 0.143 | 0.170 | **0.208** | 0.090 | 0.135 |
| 60° | 0.043 | 0.101 | 0.145 | 0.203 | 0.240 | **0.294** | 0.127 | 0.191 |
| 70° | 0.063 | 0.147 | 0.212 | 0.297 | 0.351 | **0.430** | 0.185 | 0.279 |

The only case that passes τ = 0.4 is the worst column at θₙ = 70°, starting
above 1186 m. Nothing reaches 0.9.

What the numbers show:

- **Up to 30°, the angle barely matters.** τ rises only about 15% from
  straight down, because 1/cos θₙ stays close to 1.
- **Above 30°, it climbs quickly.** τ doubles by 60° and roughly triples by
  70°.
- **Curvature is negligible across this range.** The spherical result is
  within 0.2% of τ_vert / cos θₙ up to 70°.

## Files

| Script | Output (in `figures/`) |
|---|---|
| `gradient_3d_nadir.py` | `gradient_3d_nadir.html/.png`: 3D box with rays at the seven angles; the legend shows each τ. At this scale all the rays land within 4 km of the start, so they overlap. Change them with `--angles …`. |
| `fig1_tau_nadir_altitude.py` | `fig1_tau_nadir_altitude.png/.csv`, `_selected.csv`: τ(θₙ, z₀) at 50°N 188°E |
| `max_tau_per_angle.py` | `max_tau_00deg.png` … `max_tau_70deg.png`: for each angle, a map of the worst-case τ per grid cell (maximum over all seasons and times, from 1300 m) and τ against starting height in the worst column. Run it as `python max_tau_per_angle.py ../data/bext_arcadia.nc figures`. |
| `fig6_tau_exponential_nadir.py` | `fig6_tau_exponential_nadir_minmeanmax.png`: minimum, mean and maximum τ against θₙ, using the exponential profile; also `fig6b_exponential_fit.png` and `fig6_exponential_fits.csv`, `fig6_tau_selected_angles.csv` |

Each script runs on its own and reads `../data/bext_arcadia.nc`, so run step
02 of the main package first; `../run_all.sh` does that. Then run:

```bash
cd fixed-angle-nadir-relative
python gradient_3d_nadir.py
python fig1_tau_nadir_altitude.py
python max_tau_per_angle.py ../data/bext_arcadia.nc figures
python fig6_tau_exponential_nadir.py
```
