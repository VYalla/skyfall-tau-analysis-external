# Slant dust optical depth over Arcadia Planitia: reproduction package

This package contains the code and data that produce three results:

- the 3D dust-extinction graph, `figures/gradient_3d.html`
- Fig 1, slant optical depth τ against ray angle and starting height
- Fig 6, the minimum, mean and maximum τ using an exponential extinction
  profile

All of it is built from the Mars Climate Database (MCD v6.2). Each script runs
on its own: none imports another. Each script reads the files written by the
step before it.

## Quick start (from the included data)

```bash
conda env create -f environment.yml
conda activate mcd
./run_all.sh        # about 1 minute; writes data/bext_arcadia.nc and figures/
```

The `figures/` folder ships with reference copies of every output, so you can
check your run against them.

## Pipeline

| Step | Script | Input → output | What it does |
|---|---|---|---|
| 00 | `00_build_mcd_python.sh` | MCD Fortran → `fmcd` Python module | Builds the MCD interface (only needed for step 01) |
| 01 | `01_extract_mcd.py` | MCD data → `data/mcd_arcadia.nc` | Extracts the dust mass mixing ratio q and air density ρ_air |
| 02 | `02_compute_bext.py` | `mcd_arcadia.nc` → `data/bext_arcadia.nc` | β_ext = q · ρ_air · κ_ext |
| 03 | `03_gradient_3d.py` | `bext_arcadia.nc` → `figures/gradient_3d.html/.png` | Interactive 3D box of β_ext with sliders, plus the 10° and 30° rays |
| 04 | `04_fig1_tau_angle_altitude.py` | `bext_arcadia.nc` → `figures/fig1_*` | τ(angle, starting height) at 50°N 188°E, using the mean field |
| 05 | `05_fig6_tau_exponential.py` | `bext_arcadia.nc` → `figures/fig6_*` | Exponential fit to each column; minimum, mean and maximum τ |

Each script's header describes its method in full. Run a script with `-h` to
see its options. For example, `python 03_gradient_3d.py --ls 225 --lt 14` draws
one season and time of day instead of the annual mean.

## Contents

```
README.md, environment.yml, run_all.sh
00_build_mcd_python.sh … 05_fig6_tau_exponential.py   the pipeline (table above)
data-source/extract_mcd.py   the original extraction script used for this study
MCD_6.2/                     the full Mars Climate Database v6.2 (5.5 GB), as used
range-values.txt             the requested region / heights / variables
equations.md                 the β_ext derivation
data/                        extracted and derived data (NetCDF + CSV)
figures/                     reference outputs
fixed-angle-nadir-relative/  the 3D graph, Fig 1 and Fig 6 redrawn with the off-nadir angle θₙ (0 = straight down)
```

`MCD_6.2/` is the complete distribution used here:

- `data/clim_aveEUV/`: the climatology, average solar EUV (dust scenario 1).
  It is the only scenario installed, so the dust-storm and per-Mars-Year
  scenarios are not available.
- `data/mola32.nc` and the other topography and gravity files.
- `mcd/`: the Fortran source.
- `mcd/interfaces/python/`: the Python interface. It contains a `fmcd` module
  prebuilt for Linux and Python 3.11.

In the GitHub repository, `MCD_6.2/data/` and `MCD_6.2/doc/` are stored with
Git LFS. Install it (`git lfs install`) before cloning, or run `git lfs pull`
afterwards. Without it, those files are small pointer files.

The MCD is free for scientific use if its origin is credited and LMD is kept
informed. Commercial use needs their authorisation. See
`MCD_6.2/COPYRIGHT.html`.

## Data

| File | Contents |
|---|---|
| `data/mcd_arcadia.nc`, `.csv` | MCD dust mass mixing ratio `dust_mmr` (kg/kg) and air density `density` (kg/m³) |
| `data/bext_arcadia.nc`, `.csv` | `rho_dust` (kg/m³) and β_ext at 0.67 µm (`bext_067um`) and 9 µm (`bext_9um`), in m⁻¹ |

The CSVs are long format: one row per (ls, localtime, height, lat, lon), giving
442,368 rows.

The data covers:

- **Region:** the MCD native grid points inside Arcadia Planitia
  (33.87–64.17°N, 165.86–210.43°E; see `range-values.txt`). That is
  37.5–63.75°N every 3.75° and 168.75–208.125°E every 5.625°.
- **Heights above the surface:** 4.48, 23.54, 74.77, 186.96, 397.70, 738.87,
  1201.70 and 1300 m.
- **Time:** Ls 0–355° every 5°, and local time 0–22 h every 2 h.
- **MCD settings:** dust scenario 1, no perturbations, high-resolution
  topography.

## Method in brief

- **Extinction.** β_ext = q · ρ_air · κ_ext, with
  κ_ext = 3Q_ext / (4ρ_p r_eff). With r_eff = 1.5 µm, ρ_p = 2500 kg/m³ and
  Q_ext = 3.04, this gives κ_ext = 608 m²/kg at 0.67 µm (330 m²/kg at 9 µm).
  See `equations.md`.
- **Vertical profile.** The MCD levels are interpolated with shape-preserving
  cubic interpolation (PCHIP) on log β, onto a 1 m grid. Below the lowest
  level (about 4.5 m), β is held at that level's value.
- **Slant optical depth.** For a straight ray leaving height z₀ at angle θ
  below the local horizontal over a spherical Mars (R = 3389.5 km):

  ```
  τ(θ, z₀) = ∫₀^z₀ β(h) (R+h) / sqrt((R+h)² − (R+z₀)² cos²θ) dh
  ```

  This becomes τ_vertical / sin θ for a flat Mars. β is read from one vertical
  column, which is accurate to within 0.15% of a full 3D trace: a ray travels
  only 2–37 km sideways, while the MCD grid spacing is about 220 km.
- **Fig 6.** Each of the 55,296 columns (8 latitudes × 8 longitudes × 72 Ls ×
  12 local times) gets its own least-squares fit of log β = log b₀ − z/H. The
  minimum, mean and maximum τ over all columns are then taken for each angle
  and starting height.
- **3D graph rays.** These use flat-Mars geometry: 0.3637 at 10°, against the
  spherical 0.3661 in Fig 1, which is a 0.7% difference.

## Key numbers (0.67 µm, ray from 1300 m)

| | 10° | 30° |
|---|---|---|
| Fig 1: mean field at 50°N 188°E | 0.366 | 0.126 |
| Fig 6: exponential profile, min / mean / max | 0.103 / 0.366 / 0.839 | 0.035 / 0.126 / 0.290 |
| Same with the MCD profile itself, min / mean / max | 0.103 / 0.367 / 0.851 | 0.036 / 0.127 / 0.294 |

The maximum occurs at Ls 225° (the dusty season), 08:00 local time, at
37.5°N 180°E.

## Re-extracting the data from the MCD

The MCD is included, so the data can be regenerated from scratch. There are
three ways to do it, and all of them reproduce `data/mcd_arcadia.nc` exactly.

1. **The original script.** It uses the bundled `MCD_6.2/` and its prebuilt
   `fmcd` module, and runs in about 1 minute:

   ```bash
   python data-source/extract_mcd.py --outdir data      # writes data/mcd_arcadia.nc + .csv
   ```

2. **The pipeline version.** Same extraction, plus a check on the MCD path
   length:

   ```bash
   python 01_extract_mcd.py                             # writes data/mcd_arcadia.nc
   ```

3. **Rebuild the MCD interface first.** Needed if the prebuilt `fmcd` does not
   load on your machine (different OS or Python version, or no conda
   NetCDF):

   ```bash
   ./run_all.sh --extract              # = ./00_build_mcd_python.sh MCD_6.2, then steps 01-05
   ```

   You can also point it at another MCD copy:
   `./run_all.sh --extract /path/to/MCD_6.2`.

Notes:

- **Build changes.** `00_build_mcd_python.sh` replaces the MCD's own
  `mcd/interfaces/python/fmcd_gfortran.sh`, which has a hard-coded path. It
  differs in three ways. It takes NetCDF from the conda env. It uses f2py's
  meson backend, because numpy 2 no longer has distutils. It drops
  `-ffree-form`, which breaks the fixed-form wrappers that f2py generates.
- **Path length.** The MCD Fortran code stores file paths in fixed-length
  strings. If the path to `MCD_6.2/data/` is longer than about 130 characters,
  the MCD crashes with a segmentation fault.
  - `01_extract_mcd.py` checks for this, uses a relative path where it can,
    and otherwise stops with a message.
  - The original script does not check. It reaches the data through
    `data-source/../MCD_6.2/data/`, so keep the path to the unpacked
    `camera-ready` folder under about 90 characters. `~/camera-ready` is fine.

## Caveats

- The MCD climatology is an average year, with no dust storms. The maxima are
  for typical conditions, not for storm events.
- κ_ext is one constant (r_eff = 1.5 µm). τ scales in direct proportion to it.
- The field stops at 1300 m, and the MCD resolution is about 220 × 330 km.
