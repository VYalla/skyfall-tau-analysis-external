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
it is zero, meaning the ray points straight at the centre. From 1300 m the ray
reaches the ground only for θₙ below 88.41°, so the plots stop at 88°. Near
that limit the flat formula grows without bound as 1/cos θₙ, but the spherical
formula stays finite.

| Below horizontal θ | Off-nadir θₙ | Path factor 1/cos θₙ | τ from 1300 m, mean field at 50°N 188°E |
|---|---|---|---|
| 90° | 0° (nadir) | 1 | 0.0632 |
| 30° | 60° | 2 | 0.1264 |
| 10° | 80° | 5.76 | 0.3661 |
| 2° | 88° | 28.7 | 2.2830 |

These numbers are identical to the main package's: only the angle convention
changes.

## Files

| Script | Output (in `figures/`) |
|---|---|
| `gradient_3d_nadir.py` | `gradient_3d_nadir.html/.png`: 3D box with rays at θₙ = 80° and 60°. Change them with `--angles 0 45 80`. |
| `fig1_tau_nadir_altitude.py` | `fig1_tau_nadir_altitude.png/.csv`: τ(θₙ, z₀) at 50°N 188°E |
| `fig6_tau_exponential_nadir.py` | `fig6_tau_exponential_nadir_minmeanmax.png`: minimum, mean and maximum τ against θₙ, using the exponential profile; also `fig6b_exponential_fit.png` and `fig6_exponential_fits.csv` |

Each script runs on its own and reads `../data/bext_arcadia.nc`, so run step
02 of the main package first; `../run_all.sh` does that. Then run:

```bash
cd fixed-angle-nadir-relative
python gradient_3d_nadir.py
python fig1_tau_nadir_altitude.py
python fig6_tau_exponential_nadir.py
```
