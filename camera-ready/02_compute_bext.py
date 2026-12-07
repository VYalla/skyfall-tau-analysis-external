#!/usr/bin/env python3
"""
Step 02: dust extinction coefficient from the MCD fields (equations.md).

    kappa_ext = 3 Q_ext / (4 rho_p r_eff)          [m^2/kg]
    beta_ext  = q * rho_air * kappa_ext            [m^-1]

with r_eff = 1.5 um, rho_p = 2500 kg/m3, Q_ext(0.67 um) = 3.04
-> kappa_ext = 608 m^2/kg at 0.67 um, and 608 / 1.84 = 330 m^2/kg at 9 um.

Input : data/mcd_arcadia.nc   (step 01, included)
Output: data/bext_arcadia.nc  (add --csv for a CSV copy)
"""
import argparse
import os

import xarray as xr

HERE = os.path.dirname(os.path.abspath(__file__))
R_EFF = 1.5e-6           # m
RHO_P = 2500.0           # kg/m^3
Q_EXT_VIS = 3.04         # Mie Q_ext at 0.67 um, r_eff = 1.5 um
VIS_TO_IR = 1.84         # Q_ext(0.67 um) / Q_ext(9 um)
KAPPA_VIS = 3 * Q_EXT_VIS / (4 * RHO_P * R_EFF)
KAPPA_IR = KAPPA_VIS / VIS_TO_IR


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", default=os.path.join(HERE, "data", "mcd_arcadia.nc"))
    ap.add_argument("--out", default=os.path.join(HERE, "data", "bext_arcadia.nc"))
    ap.add_argument("--csv", action="store_true", help="also write a CSV next to --out")
    args = ap.parse_args()

    ds = xr.open_dataset(args.src)
    rho_dust = ds.dust_mmr * ds.density
    out = xr.Dataset(
        {"rho_dust": rho_dust.assign_attrs(long_name="Dust mass concentration q*rho_air",
                                           units="kg/m3"),
         "bext_067um": (rho_dust * KAPPA_VIS).assign_attrs(
             long_name="Dust extinction coefficient at 0.67 um", units="m-1",
             kappa_ext_m2_per_kg=KAPPA_VIS),
         "bext_9um": (rho_dust * KAPPA_IR).assign_attrs(
             long_name="Dust extinction coefficient at 9 um", units="m-1",
             kappa_ext_m2_per_kg=KAPPA_IR)},
        attrs={**ds.attrs,
               "method": "beta_ext = q * rho_air * kappa_ext, kappa_ext = 3 Q_ext / (4 rho_p r_eff)",
               "r_eff_m": R_EFF, "rho_p_kg_m3": RHO_P,
               "Q_ext_067um": Q_EXT_VIS, "Q_ratio_vis_to_9um": VIS_TO_IR})
    out.to_netcdf(args.out)
    print(f"kappa_ext: {KAPPA_VIS:.1f} m^2/kg (0.67 um), {KAPPA_IR:.1f} m^2/kg (9 um)")
    print("wrote", args.out)
    if args.csv:
        csv = os.path.splitext(args.out)[0] + ".csv"
        out.to_dataframe().reset_index().to_csv(csv, index=False, float_format="%.6e")
        print("wrote", csv)


if __name__ == "__main__":
    main()
