# Mars Dust Extinction from MCD: Data Sourcing Notes

Dec 3, 2026 · @Vishal Yalla

The dust extinction profile can be built from two Mars Climate Database (MCD) fields, the dust mass mixing ratio and the air density, plus one Mie-derived constant. The result is β\_ext(z) = q · ρ\_air · κ\_ext.

## Data source

The MCD is a climatology. It holds one typical Mars year, as the MCD defines it, rather than observations from any particular year. Profiles built from it represent average seasonal conditions, not a specific dust event.

## Starting point and MCD inputs

The extinction coefficient at height z is the particle number density times the extinction cross-section of one particle:

```latex
\beta_{ext}(z) = n(z)\,\sigma_{ext}
```

The MCD does not give n(z) directly. It gives two fields:

- **q**: dust mass mixing ratio (kg dust per kg air)
- **ρ\_air**: atmospheric density (kg/m³)

Their product is the dust mass concentration:

```latex
\rho_{dust} \equiv q\,\rho_{air} \quad [\mathrm{kg\,m^{-3}}]
```

So the task is to rewrite β\_ext in terms of mass, not particle count.

## Mass extinction efficiency from Mie theory

The mass extinction efficiency κ\_ext (m²/kg) is the optical shadow of one grain divided by its physical mass:

```latex
\kappa_{ext} = \frac{\sigma_{ext}}{m_p}
```

The numerator is the dimensionless Mie extinction efficiency times the geometric cross-section:

```latex
\sigma_{ext} = Q_{ext}\,\pi r^2
```

The denominator is the mass of a spherical grain, material density times volume:

```latex
m_p = \rho_p \left(\tfrac{4}{3}\pi r^3\right)
```

Dividing one by the other, πr² cancels against r³ and leaves:

```latex
\kappa_{ext} = \frac{Q_{ext}\,\pi r^2}{\rho_p \left(\tfrac{4}{3}\pi r^3\right)} = \frac{3\,Q_{ext}}{4\,\rho_p\,r_{eff}}
```

For a size distribution rather than a single grain, r becomes the effective radius r\_eff and Q\_ext the size-averaged extinction efficiency at the wavelength of interest.

## Result: extinction from MCD fields

Rearrange the definition of κ\_ext to get the cross-section per grain, σ\_ext = κ\_ext · m\_p. Substituting into the starting equation:

```latex
\beta_{ext}(z) = n(z)\,\kappa_{ext}\,m_p = \big(n(z)\,m_p\big)\,\kappa_{ext}
```

Number density times grain mass is the dust mass concentration, n(z) · m\_p = ρ\_dust. So:

```latex
\beta_{ext}(z) = \rho_{dust}\,\kappa_{ext} = q\,\rho_{air}\,\kappa_{ext}
```

Units check: kg/m³ × m²/kg = m⁻¹. Both q and ρ\_air come straight from the MCD at each height. κ\_ext is a single constant once Q\_ext, ρ\_p and r\_eff are chosen.

## Symbols

| Symbol | Meaning | Units | Source |
| --- | --- | --- | --- |
| β\_ext(z) | Extinction coefficient | m⁻¹ | Derived |
| n(z) | Dust particle number density | m⁻³ | Not used directly |
| σ\_ext | Extinction cross-section per grain | m² | Mie theory |
| Q\_ext | Mie extinction efficiency | dimensionless | Mie theory |
| r, r\_eff | Grain radius / effective radius | m | Assumed |
| ρ\_p | Grain material density | kg/m³ | Assumed |
| m\_p | Mass of one grain | kg | Derived |
| κ\_ext | Mass extinction efficiency | m²/kg | Derived |
| q | Dust mass mixing ratio | kg/kg | MCD |
| ρ\_air | Atmospheric density | kg/m³ | MCD |
| ρ\_dust | Dust mass concentration | kg/m³ | Derived |



## Values for Martian dust

Using the parameters of the LMD Mars GCM, the model behind the MCD, the baseline is κ\_ext ≈ 610 m²/kg at 0.67 µm. That makes β\_ext(z) ≈ 610 · q · ρ\_air (m⁻¹).

| Quantity | Value | Type | Basis and source |
| --- | --- | --- | --- |
| r\_eff | 1.5 µm (v\_eff 0.3) | Assumed | Canonical Mars dust size, used in the LMD GCM ([Madeleine et al. 2011](https://gemelli.colorado.edu/~lmontabone/Madeleine_et_al_2011.pdf)); \~1.0 µm is common in clear conditions and larger sizes occur in storms ([Guzewich et al. 2014](https://atmos.nmsu.edu/data_and_services/atmospheres_data/JUNO/tmp2/document/guzewich_et_al_2014.pdf)) |
| ρ\_p | 2500 kg/m³ | Assumed | LMD GCM value ([Madeleine et al. 2011](https://gemelli.colorado.edu/~lmontabone/Madeleine_et_al_2011.pdf); [Spiga et al. 2013](https://arxiv.org/pdf/1208.5030)) |
| Q\_ext (0.67 µm) | 3.04 | Mie theory | For r\_eff = 1.5 µm; 3.19 at 1 µm, 2.92 at 3 µm ([Wong et al. 2020](https://arxiv.org/pdf/2008.11198)) |
| Q\_ext(0.67 µm) / Q\_ext(9 µm) | 1.84 | Mie theory | Wolff et al. dust properties ([Madeleine et al. 2011](https://gemelli.colorado.edu/~lmontabone/Madeleine_et_al_2011.pdf)) |
| σ\_ext | 2.15 × 10⁻¹¹ m² | Derived | Q\_ext · πr² |
| m\_p | 3.53 × 10⁻¹⁴ kg | Derived | ρ\_p · (4/3)πr³ |
| κ\_ext (0.67 µm) | ≈ 610 m²/kg | Derived | 3Q\_ext / (4ρ\_p r\_eff) |
| κ\_ext (9 µm) | ≈ 330 m²/kg | Derived | Visible value ÷ 1.84 |

