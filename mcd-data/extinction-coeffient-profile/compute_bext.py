#!/usr/bin/env python3
"""
Dust extinction coefficient profile from MCD fields (see equations.md):

    kappa_ext = 3 Q_ext / (4 rho_p r_eff)          [m^2/kg]
    beta_ext(z) = q(z) * rho_air(z) * kappa_ext     [m^-1]

Input : ../data-source/output/mcd_arcadia.nc  (from extract_mcd.py)
Output: bext_arcadia.nc / bext_arcadia.csv in this folder

Run inside the `mcd` conda env:  python compute_bext.py
"""
import os

import xarray as xr

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "data-source", "output", "mcd_arcadia.nc")

# Values for Martian dust (equations.md, LMD GCM parameters)
R_EFF = 1.5e-6           # m
RHO_P = 2500.0           # kg/m^3
Q_EXT_VIS = 3.04         # Mie Q_ext at 0.67 um for r_eff = 1.5 um
VIS_TO_IR = 1.84         # Q_ext(0.67 um) / Q_ext(9 um)

KAPPA_VIS = 3 * Q_EXT_VIS / (4 * RHO_P * R_EFF)   # ~608 m^2/kg
KAPPA_IR = KAPPA_VIS / VIS_TO_IR                  # ~330 m^2/kg


def main():
    ds = xr.open_dataset(SRC)
    rho_dust = ds.dust_mmr * ds.density             # kg/m^3
    out = xr.Dataset(
        {
            "rho_dust": rho_dust.assign_attrs(
                long_name="Dust mass concentration q*rho_air", units="kg/m3"),
            "bext_067um": (rho_dust * KAPPA_VIS).assign_attrs(
                long_name="Dust extinction coefficient at 0.67 um", units="m-1",
                kappa_ext_m2_per_kg=KAPPA_VIS),
            "bext_9um": (rho_dust * KAPPA_IR).assign_attrs(
                long_name="Dust extinction coefficient at 9 um", units="m-1",
                kappa_ext_m2_per_kg=KAPPA_IR),
        },
        attrs={**ds.attrs,
               "method": "beta_ext = q * rho_air * kappa_ext, "
                         "kappa_ext = 3 Q_ext / (4 rho_p r_eff)",
               "r_eff_m": R_EFF, "rho_p_kg_m3": RHO_P,
               "Q_ext_067um": Q_EXT_VIS, "Q_ratio_vis_to_9um": VIS_TO_IR},
    )
    print(f"kappa_ext(0.67 um) = {KAPPA_VIS:.1f} m^2/kg")
    print(f"kappa_ext(9 um)    = {KAPPA_IR:.1f} m^2/kg")
    nc = os.path.join(HERE, "bext_arcadia.nc")
    out.to_netcdf(nc)
    csv = os.path.join(HERE, "bext_arcadia.csv")
    out.to_dataframe().reset_index().to_csv(csv, index=False, float_format="%.6e")
    print("wrote", nc, "\nwrote", csv)


if __name__ == "__main__":
    main()
