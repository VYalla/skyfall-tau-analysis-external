# Slant dust optical depth over Arcadia Planitia: dependence on angle and altitude

This note explains how the slant optical depth τ of a ray pointing down toward
the surface changes with the ray's angle and starting height. It also gives the
largest τ the Mars Climate Database (MCD) climatology produces over Arcadia
Planitia. The code is `tau_analysis.py` in this folder. Its printed output is
in `run_output.txt` and its numbers are in `tau_tables.csv` and
`tau_max_conditions.csv`.

## Headline numbers

All values are at 0.67 µm for a ray starting at 1300 m. Angles are measured
below the local horizontal.

| Angle | τ at reference origin, year-round mean | Range over the year at the origin | Largest τ anywhere in the region, any time |
|---|---|---|---|
| 10° | **0.366** | 0.200 – 0.563 | **0.851** |
| 30° | **0.126** | 0.069 – 0.194 | **0.294** |

The reference origin is 50°N, 188°E, near the middle of the region. Both
largest values occur at the same time and place: solar longitude Ls 225°
(northern autumn, the dusty season), 08:00 local time, at the southern edge of
the region (37.5°N, 180°E).

There is no single maximum τ. τ grows roughly as 1/sin θ as the ray gets
shallower. It keeps rising until the ray only just reaches the ground. At
1300 m that limit is θ ≈ 1.59° (the horizon dip angle); below it the ray
misses the surface altogether. The useful answer is therefore τ_max as a
function of angle, shown in Fig 4a and in the table below.

## Data and method

### 1. Extinction field

The extinction coefficient comes from the MCD as β_ext(z) = q · ρ_air · κ_ext
(see `mcd-data/extinction-coeffient-profile/equations.md`). Here q is the dust
mass mixing ratio, ρ_air the air density, and κ_ext = 608 m²/kg at 0.67 µm.

- **Source:** MCD v6.2, dust scenario 1 (climatology, average solar EUV), with
  no perturbations.
- **Grid:** the model's native grid inside the box: 8 latitudes (37.5–63.75°N)
  × 8 longitudes (168.75–208.125°E). There are 8 heights: the model levels at
  about 4, 24, 75, 187, 398, 739 and 1202 m, plus 1300 m.
- **Time:** 72 solar longitudes (every 5°) × 12 local times (every 2 h).

### 2. Vertical profiles

Each MCD column (one location at one season and time) is interpolated onto a
1 m height grid from 0 to 1300 m. The interpolation is shape-preserving cubic
(PCHIP), applied to log β. β falls off roughly exponentially with height, so
interpolating its logarithm is smooth, cannot overshoot between levels, and
cannot go negative. Below the lowest model level (about 4.5 m), β is held at
the value of that level.

### 3. Slant path over a spherical Mars

Consider a straight ray leaving height z₀ at angle θ below the local
horizontal. Along any straight line, the quantity r · cos(elevation) stays
constant (r is the distance from Mars' centre). This gives the path length per
unit height at every height h, and so

```
τ(θ, z₀) = ∫₀^z₀ β(h) · (R + h) / sqrt( (R + h)² − (R + z₀)² cos² θ ) dh,    R = 3389.5 km
```

For a flat Mars (R → ∞) this reduces to the familiar τ = τ_vertical / sin θ.

- **When the ray reaches the ground:** only if θ is larger than the horizon dip
  angle, arccos(R / (R + z₀)). That is 1.59° at 1300 m and 0.44° at 100 m.
- **Grid used:** angles from 2° to 90° (every 0.25° below 10°, every 1°
  above), and starting heights from 25 m to 1300 m every 25 m.
- **Computation:** the integral is turned into a weight matrix W[θ, z₀, h].
  τ for every column, angle and height then comes from a single matrix
  multiply.

### 4. The horizontal-homogeneity assumption, and its check

The formula above reads β from a single vertical column, so it ignores how β
changes sideways along the ray. That is reasonable because a ray travels only
2–37 km sideways (at 30° and 2°, from 1300 m). That is small next to the
~220 km spacing of the MCD grid.

To check it, I traced full 3D rays over the sphere through the interpolated
3D field, at the origin with year-round mean conditions:

| Angle | Column formula | Full 3D trace | Difference | Flat-Mars τ |
|---|---|---|---|---|
| 2° | 2.2831 | 2.2796 | +0.15 % | 1.8098 |
| 5° | 0.7449 | 0.7447 | +0.04 % | 0.7247 |
| 10° | 0.3661 | 0.3661 | +0.02 % | 0.3637 |
| 30° | 0.1264 | 0.1264 | +0.01 % | 0.1263 |
| 60° | 0.0729 | 0.0729 | 0.00 % | 0.0729 |

The column formula is accurate to better than 0.2 % everywhere in the analysed
range. The interactive `ray_explorer.html` traces in full 3D and gives the
same 10° and 30° values (0.3661 and 0.1264).

### 5. What was computed

1. **Year-round mean at the origin.** The mean field (all seasons and local
   times averaged) is interpolated to 50°N, 188°E. This gives τ(θ, z₀) for
   Figs 1, 2 and 3.
2. **Season and time of day at the origin.** The same calculation for each of
   the 864 (Ls, local time) profiles at the origin. This gives the dark bands
   in Fig 3a.
3. **Every column in the region.** 64 locations × 72 Ls × 12 local times =
   55,296 columns. For each (θ, z₀) I kept the minimum, mean and maximum τ,
   and where and when the maximum occurs. I also kept every τ at 10° and 30°
   from 1300 m, for the distributions in Fig 4b.

## Results

### τ vs angle (Fig 1, Fig 2)

![Fig 1](fig1_tau_angle_altitude.png)
![Fig 2](fig2_tau_vs_angle.png)

- **τ follows 1/sin θ for θ above about 5°.** On log–log axes the curves are
  straight lines that level off toward 90°.
  - Going from 30° to 10° multiplies τ by 2.9.
  - Going from 10° to 2° multiplies it by a further 6.2.
- **Mars' curvature only matters at shallow angles** (Fig 2b). It lengthens
  the path because the ground curves away below the ray. From 1300 m it adds:

  | Angle | Increase over flat Mars |
  |---|---|
  | 2° | +26 % |
  | 3° | +9 % |
  | 5° | +3 % |
  | 10° | +0.7 % |
  | 30° | < 0.1 % |

  The 10° value from the earlier flat-geometry script (0.3637) is therefore
  0.7 % low. **0.366 is the value to use.**

| τ at the origin, year-round mean | z₀ = 100 m | 300 m | 500 m | 800 m | 1000 m | 1300 m |
|---|---|---|---|---|---|---|
| 2° | 0.183 | 0.506 | 0.826 | 1.326 | 1.684 | 2.283 |
| 5° | 0.073 | 0.196 | 0.311 | 0.478 | 0.586 | 0.745 |
| 10° | 0.036 | 0.098 | 0.155 | 0.237 | 0.290 | 0.366 |
| 15° | 0.024 | 0.066 | 0.104 | 0.159 | 0.194 | 0.245 |
| 20° | 0.019 | 0.050 | 0.079 | 0.120 | 0.146 | 0.185 |
| 30° | 0.013 | 0.034 | 0.054 | 0.082 | 0.100 | 0.126 |
| 45° | 0.009 | 0.024 | 0.038 | 0.058 | 0.071 | 0.089 |
| 60° | 0.007 | 0.020 | 0.031 | 0.047 | 0.058 | 0.073 |
| 90° | 0.006 | 0.017 | 0.027 | 0.041 | 0.050 | 0.063 |

### τ vs starting altitude (Fig 3)

![Fig 3](fig3_tau_vs_altitude.png)

- **τ grows almost linearly with z₀.** β near the surface is only about 1.6×
  its value at 1300 m (0.071 vs 0.044 km⁻¹ in the mean). So each extra metre
  of height adds about the same amount of τ.
  - The curve bends slightly (Fig 3b) because the lowest few hundred metres
    are dustier.
  - Starting at 500 m gives 42 % of the τ from 1300 m; starting at 800 m
    gives 65 %.
- **The shape of τ(z₀)/τ(1300 m) is the same for every angle** outside the
  grazing regime. The 10° and 30° curves lie on top of each other.
- **Time matters more than location.** At a fixed point, the daily-mean τ
  varies by about 2.2× through the year, and by 2.8× when time of day is
  included (Fig 3a dark band; also `tau_summary.png`, panel D).
  - It is lowest around Ls 135° (late northern summer).
  - It is highest around Ls 220–260° (the dusty season).
  - Across the region, the year-round mean varies by only ±12 %
    (`tau_summary.png`, panel C).

### Maximum τ (Fig 4)

![Fig 4](fig4_max_tau.png)

Ray from z₀ = 1300 m. The minimum, mean and maximum are over all 55,296
(location, season, time) cases.

| Angle | Minimum | Mean | Maximum | Where and when the maximum occurs |
|---|---|---|---|---|
| 2° | 0.615 | 2.287 | **5.436** | Ls 225°, 08 h, 37.5°N 180°E |
| 5° | 0.209 | 0.747 | **1.735** | same |
| 10° | 0.103 | 0.367 | **0.851** | same |
| 15° | 0.069 | 0.245 | **0.569** | same |
| 20° | 0.052 | 0.185 | **0.430** | same |
| 30° | 0.036 | 0.127 | **0.294** | same |
| 45° | 0.025 | 0.090 | **0.208** | same |
| 60° | 0.021 | 0.073 | **0.170** | same |
| 90° | 0.018 | 0.063 | **0.147** | same |

- **The maximum always comes from the dustiest column.** It is the same
  location, season and time at every angle and starting height. Since τ
  increases with z₀, the maximum is always at the top of the domain
  (z₀ = 1300 m).
- **Typical vs extreme values.** At 10° the median is 0.360 and 95 % of cases
  fall below 0.552. The largest value, 0.851, is about 2.3× the typical value.
  At 30° the median is 0.124, the 95th percentile 0.191 and the maximum 0.294.

### Minimum, mean and maximum by angle and starting height (Fig 5)

![Fig 5](fig5_tau_angle_altitude_minmeanmax.png)

This is Fig 4a extended to every starting height. Each panel shows τ against
angle, with one line for each z₀ from 100 to 1300 m in steps of 100 m. Each
panel takes one statistic over all 55,296 cases: the minimum, the mean or the
maximum. The three panels share a y-axis, so they can be compared directly.

- **Mean and maximum.** The lines are evenly spaced, so τ grows almost
  linearly with z₀, as in Fig 3.
- **Minimum.** The lines spread apart at low z₀: from 100 m the minimum is
  about 20× below the mean, against about 4× from 1300 m. In the cleanest
  cases the lowest ~200 m holds much less dust than the air above it.
- In the maximum panel every point comes from the same column (Ls 225°,
  08 h, 37.5°N 180°E). The minimum and mean panels summarise all cases and do
  not follow any single column.

### Exponential profile β(z) = b₀·e^(−z/H) (Fig 6, `tau_exponential.py`)

![Fig 6](fig6_tau_exponential_minmeanmax.png)
![Fig 6b](fig6b_exponential_fit.png)

Fig 6 repeats Fig 5, with one change: each MCD column's profile is replaced by
a single exponential fitted to it.

- **How the fit was made.** It is a least-squares fit of log β against height,
  on the 1 m interpolated column from 0 to 1300 m, so every metre counts
  equally.
- **Fitted values.** The median scale height is H ≈ 4.9 km. The fit to the
  mean column gives b₀ = 0.056 km⁻¹ and H = 4.3 km.
- **Fit quality.** The median RMS error is 2.8% and the 95th percentile is
  12%. In 2% of columns β increases with height, which gives H < 0; those fits
  were kept as they are.
- **Calculation and check.** τ uses the same spherical weights as before. For
  a flat Mars it has the closed form τ = b₀H(1 − e^(−z₀/H)) / sin θ, which
  agrees with the matrix result to within 0.1% at 30°.

From z₀ = 1300 m the exponential profile reproduces the MCD-profile τ closely:

| From 1300 m | Exponential: min / mean / max | MCD profile: min / mean / max |
|---|---|---|
| 10° | 0.103 / 0.366 / 0.839 | 0.103 / 0.367 / 0.851 |
| 30° | 0.035 / 0.126 / 0.290 | 0.036 / 0.127 / 0.294 |

The exponential cannot represent the dust spike in the lowest ~200 m of the
dustiest columns (Fig 6b, left), or the dust-depleted surface layer of the
cleanest ones. So it is accurate for rays starting near the top of the domain,
but wrong for low starting heights. From 100 m it gives about half the maximum
τ of the MCD profile, and up to about 6× the minimum.

## Caveats

- **Climatology only.** The MCD climatology is an average year. It does not
  contain global or regional dust storms. A real storm can raise the dust
  optical depth several-fold, so these maxima are maxima of typical
  conditions, not of extreme events. MCD scenario 4–6 (dust storm) or the
  per-Mars-Year scenarios would be needed for that, and their data files are
  not in this installation.
- **κ_ext is a single constant.** It assumes r_eff = 1.5 µm and
  ρ_p = 2500 kg/m³. τ scales directly with κ_ext. Dust size changes with
  season and storms (MCD extvar 42 gives r_eff) and would move τ by tens of
  percent. At 9 µm, divide every τ by 1.84.
- **Field top at 1300 m.** The field was extracted only up to 1300 m, so
  z₀ ≤ 1300 m. The analysis stops at 2° to stay clear of the grazing limit;
  closer to 1.59° τ rises sharply.
- **Straight rays with no refraction.** Refraction in Mars' thin atmosphere is
  negligible at these angles.
- **Resolution.** The MCD horizontal resolution is about 220 km × 330 km. Any
  dust structure smaller than that, such as local dust devils, is not
  represented.

## Reproducing

```bash
conda activate mcd
cd graph-src/tau-analysis
python tau_analysis.py > run_output.txt     # ~20 s; writes fig1..fig5, CSVs
python tau_exponential.py > run_output_exponential.txt   # ~15 s; fig6, fig6b, fits CSV
```

Other related files:
- `../ray_explorer.html`: interactive single-ray calculator.
- `../tau_summary.py`: seasonal and map summary figure.
