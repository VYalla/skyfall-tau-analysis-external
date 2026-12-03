#!/usr/bin/env python3
"""
Extract Mars Climate Database (MCD v6.2) dust mass mixing ratio and atmospheric
density over Arcadia Planitia, on MCD's native horizontal grid, for the full
Mars year and all local times.  Ranges come from range-values.txt.

Run inside the `mcd` conda env:
    conda activate mcd
    python extract_mcd.py                 # defaults below
    python extract_mcd.py --ls-step 1     # finer seasonal sampling

Outputs (in ./output/):
    mcd_arcadia.nc   - NetCDF, dims (ls, localtime, height, lat, lon)
    mcd_arcadia.csv  - same data in long/tidy format
"""
import argparse
import os
import sys
from contextlib import contextmanager

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MCD_ROOT = os.path.join(HERE, "..", "MCD_6.2")
DATA_DIR = os.path.join(MCD_ROOT, "data") + "/"
sys.path.insert(0, os.path.join(MCD_ROOT, "mcd", "interfaces", "python"))
from fmcd import mcd  # noqa: E402  (built by fmcd_gfortran.sh)

# ---- Region from range-values.txt (Arcadia Planitia) -------------------------
LAT_MIN, LAT_MAX = 33.87, 64.17          # deg N
LON_MIN, LON_MAX = 165.86, 210.43        # deg E (0-360)
Z_MIN, Z_MAX = 0.0, 1300.0               # m above surface

# ---- MCD native grid ---------------------------------------------------------
# GCM grid: 3.75 deg lat x 5.625 deg lon (from clim_*_me.nc)
NATIVE_LAT = np.arange(-90.0, 90.0 + 1e-9, 3.75)
NATIVE_LON = np.arange(0.0, 360.0, 5.625)
# Approximate heights above surface of the lowest GCM levels (from the
# 'altitude' variable in clim_*_me.nc, km -> m), plus the 1300 m upper bound.
NATIVE_Z = np.array([4.48, 23.54, 74.77, 186.96, 397.70, 738.87, 1201.70])
# MCD stores 12 local times per sol (every 2 h)
NATIVE_LT = np.arange(0.0, 24.0, 2.0)

# extvar indices (1-based in Fortran -> 0-based here)
IX_DUST_MMR = 40   # extvar(41) Dust mass mixing ratio (kg/kg)


@contextmanager
def silence_fortran_stdout():
    """MCD prints 'Loading ...' messages from Fortran; hide them."""
    sys.stdout.flush()
    saved = os.dup(1)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 1)
    try:
        yield
    finally:
        os.dup2(saved, 1)
        os.close(devnull)
        os.close(saved)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ls-step", type=float, default=5.0,
                    help="solar longitude step in deg (default 5; MCD climatology "
                         "is 12 monthly means, interpolated in Ls)")
    ap.add_argument("--scenario", type=int, default=1,
                    help="MCD dust scenario (default 1 = climatology, average "
                         "solar EUV; the only one whose data is in this install)")
    ap.add_argument("--no-hires", action="store_true",
                    help="disable high-resolution (MOLA 32 px/deg) topography")
    ap.add_argument("--outdir", default=os.path.join(HERE, "output"))
    ap.add_argument("--no-csv", action="store_true")
    args = ap.parse_args()

    lats = NATIVE_LAT[(NATIVE_LAT >= LAT_MIN) & (NATIVE_LAT <= LAT_MAX)]
    lons = NATIVE_LON[(NATIVE_LON >= LON_MIN) & (NATIVE_LON <= LON_MAX)]
    zs = np.append(NATIVE_Z[(NATIVE_Z >= Z_MIN) & (NATIVE_Z <= Z_MAX)], Z_MAX)
    lss = np.arange(0.0, 360.0, args.ls_step)
    lts = NATIVE_LT
    hires = 0 if args.no_hires else 1

    shape = (len(lss), len(lts), len(zs), len(lats), len(lons))
    dust = np.full(shape, np.nan, dtype=np.float64)
    dens = np.full(shape, np.nan, dtype=np.float64)
    ntot = int(np.prod(shape))
    print(f"lat : {lats}\nlon : {lons}\nz   : {zs} m\n"
          f"Ls  : {lss[0]}..{lss[-1]} step {args.ls_step} ({len(lss)})\n"
          f"LT  : {lts} h\nscenario={args.scenario} hires={hires} -> {ntot} MCD calls",
          flush=True)

    extkeys = np.zeros(100, dtype=np.int32)
    extkeys[IX_DUST_MMR] = 1
    zkey, datekey, perturkey = 3, 1, 1   # height above surface, Mars date (Ls), no perturbation
    nerr = 0
    # Ls outermost so MCD only reloads seasonal files when the month changes
    for i, ls in enumerate(lss):
        with silence_fortran_stdout():
            for j, lt in enumerate(lts):
                for k, z in enumerate(zs):
                    for a, lat in enumerate(lats):
                        for b, lon in enumerate(lons):
                            (_pres, rho, _temp, _u, _v, _mean, ext, _seed, ier) = mcd.call_mcd(
                                zkey, float(z), float(lon), float(lat), hires,
                                datekey, float(ls), float(lt), DATA_DIR,
                                args.scenario, perturkey, 0.0, 0.0, extkeys)
                            if ier != 0:
                                nerr += 1
                                continue
                            dens[i, j, k, a, b] = rho
                            dust[i, j, k, a, b] = ext[IX_DUST_MMR]
        print(f"  Ls {ls:6.1f}  done ({i + 1}/{len(lss)})", flush=True)
    if nerr:
        print(f"WARNING: {nerr} calls returned an error (stored as NaN)")

    os.makedirs(args.outdir, exist_ok=True)
    import xarray as xr
    ds = xr.Dataset(
        {
            "dust_mmr": (("ls", "localtime", "height", "lat", "lon"), dust,
                         {"long_name": "Dust mass mixing ratio", "units": "kg/kg",
                          "mcd_field": "extvar(41)"}),
            "density": (("ls", "localtime", "height", "lat", "lon"), dens,
                        {"long_name": "Atmospheric density", "units": "kg/m3"}),
        },
        coords={
            "ls": ("ls", lss, {"long_name": "Solar longitude", "units": "deg"}),
            "localtime": ("localtime", lts,
                          {"long_name": "Local true solar time", "units": "Martian hours"}),
            "height": ("height", zs, {"long_name": "Height above local surface", "units": "m"}),
            "lat": ("lat", lats, {"units": "degrees_north"}),
            "lon": ("lon", lons, {"units": "degrees_east"}),
        },
        attrs={
            "source": "Mars Climate Database v6.2 (call_mcd via f2py)",
            "region": "Arcadia Planitia",
            "dust_scenario": args.scenario,
            "high_res_topography": hires,
            "perturbation": "none (mean values)",
        },
    )
    nc_path = os.path.join(args.outdir, "mcd_arcadia.nc")
    ds.to_netcdf(nc_path)
    print("wrote", nc_path)
    if not args.no_csv:
        csv_path = os.path.join(args.outdir, "mcd_arcadia.csv")
        ds.to_dataframe().reset_index().to_csv(csv_path, index=False, float_format="%.6e")
        print("wrote", csv_path)


if __name__ == "__main__":
    main()
