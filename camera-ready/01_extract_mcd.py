#!/usr/bin/env python3
"""
Step 01: extract dust mass mixing ratio and air density from the Mars Climate
Database (MCD v6.2) over Arcadia Planitia (range-values.txt).

  region : 33.87-64.17 N, 165.86-210.43 E  -> the MCD native grid points
           inside it: 8 lat (37.5-63.75 N, 3.75 deg) x 8 lon (168.75-208.125 E,
           5.625 deg)
  height : the MCD levels between 0 and 1300 m above the surface
           (4.48, 23.54, 74.77, 186.96, 397.70, 738.87, 1201.70 m) + 1300 m
  time   : Ls 0-355 every 5 deg x local time 0-22 h every 2 h
  MCD    : dust scenario 1 (climatology, average solar EUV), no perturbation,
           high-resolution topography, heights above the local surface

Requires the MCD data (from LMD, https://www-mars.lmd.jussieu.fr/) and the
fmcd Python module built by 00_build_mcd_python.sh. The output of this step
is already included as data/mcd_arcadia.nc, so this step is optional.

    python 01_extract_mcd.py --mcd-root /path/to/MCD_6.2      (~ 440k MCD calls)

Output: data/mcd_arcadia.nc, dims (ls, localtime, height, lat, lon),
        variables dust_mmr (kg/kg) and density (kg/m3)
"""
import argparse
import os
import sys
from contextlib import contextmanager

import numpy as np
import xarray as xr

HERE = os.path.dirname(os.path.abspath(__file__))

LAT_MIN, LAT_MAX = 33.87, 64.17          # deg N
LON_MIN, LON_MAX = 165.86, 210.43        # deg E
Z_MAX = 1300.0                           # m above surface
NATIVE_LAT = np.arange(-90.0, 90.0 + 1e-9, 3.75)
NATIVE_LON = np.arange(0.0, 360.0, 5.625)
NATIVE_Z = np.array([4.48, 23.54, 74.77, 186.96, 397.70, 738.87, 1201.70])
NATIVE_LT = np.arange(0.0, 24.0, 2.0)
IX_DUST_MMR = 40                         # extvar(41), 0-based


@contextmanager
def silence_fortran_stdout():
    """The MCD prints 'Loading ...' from Fortran; hide it."""
    sys.stdout.flush()
    saved, devnull = os.dup(1), os.open(os.devnull, os.O_WRONLY)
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
    ap.add_argument("--mcd-root", default=os.environ.get("MCD_ROOT", os.path.join(HERE, "MCD_6.2")),
                    help="MCD_6.2 folder (default $MCD_ROOT or ./MCD_6.2)")
    ap.add_argument("--ls-step", type=float, default=5.0)
    ap.add_argument("--scenario", type=int, default=1)
    ap.add_argument("--out", default=os.path.join(HERE, "data", "mcd_arcadia.nc"))
    args = ap.parse_args()

    root = os.path.abspath(args.mcd_root)
    sys.path.insert(0, os.path.join(root, "mcd", "interfaces", "python"))
    try:
        from fmcd import mcd
    except ImportError:
        sys.exit(f"cannot import fmcd from {root}/mcd/interfaces/python: "
                 "run ./00_build_mcd_python.sh first")
    # The MCD keeps file paths in fixed-length strings (e.g. character*140 for
    # mola32.nc): a longer data path overflows and segfaults. Use the shorter
    # of the absolute and relative paths, and stop if it is still too long.
    data_dir = min(os.path.join(root, "data"), os.path.relpath(os.path.join(root, "data")),
                   key=len) + "/"
    if len(data_dir) + len("mola32.nc") > 140:
        sys.exit(f"MCD data path is {len(data_dir)} characters; the MCD Fortran code needs "
                 f"under ~130. Move or symlink MCD_6.2 to a shorter path: {data_dir}")

    lats = NATIVE_LAT[(NATIVE_LAT >= LAT_MIN) & (NATIVE_LAT <= LAT_MAX)]
    lons = NATIVE_LON[(NATIVE_LON >= LON_MIN) & (NATIVE_LON <= LON_MAX)]
    zs = np.append(NATIVE_Z[NATIVE_Z <= Z_MAX], Z_MAX)
    lss = np.arange(0.0, 360.0, args.ls_step)
    shape = (len(lss), len(NATIVE_LT), len(zs), len(lats), len(lons))
    dust, dens = np.full(shape, np.nan), np.full(shape, np.nan)
    print(f"{int(np.prod(shape))} MCD calls; lat {lats}, lon {lons}, z {zs}", flush=True)

    extkeys = np.zeros(100, dtype=np.int32)
    extkeys[IX_DUST_MMR] = 1
    zkey, hires, datekey, perturkey = 3, 1, 1, 1   # above surface, hi-res topo, Ls, no perturbation
    nerr = 0
    for i, ls in enumerate(lss):                   # Ls outermost: fewest MCD file reloads
        with silence_fortran_stdout():
            for j, lt in enumerate(NATIVE_LT):
                for k, z in enumerate(zs):
                    for a, lat in enumerate(lats):
                        for b, lon in enumerate(lons):
                            r = mcd.call_mcd(zkey, float(z), float(lon), float(lat), hires,
                                             datekey, float(ls), float(lt), data_dir,
                                             args.scenario, perturkey, 0.0, 0.0, extkeys)
                            rho, ext, ier = r[1], r[6], r[8]
                            if ier != 0:
                                nerr += 1
                                continue
                            dens[i, j, k, a, b] = rho
                            dust[i, j, k, a, b] = ext[IX_DUST_MMR]
        print(f"  Ls {ls:5.1f} done ({i + 1}/{len(lss)})", flush=True)
    if nerr:
        print(f"WARNING: {nerr} MCD calls failed (stored as NaN)")

    dims = ("ls", "localtime", "height", "lat", "lon")
    ds = xr.Dataset(
        {"dust_mmr": (dims, dust, {"long_name": "Dust mass mixing ratio", "units": "kg/kg",
                                   "mcd_field": "extvar(41)"}),
         "density": (dims, dens, {"long_name": "Atmospheric density", "units": "kg/m3"})},
        coords={"ls": ("ls", lss, {"long_name": "Solar longitude", "units": "deg"}),
                "localtime": ("localtime", NATIVE_LT,
                              {"long_name": "Local true solar time", "units": "Martian hours"}),
                "height": ("height", zs, {"long_name": "Height above local surface", "units": "m"}),
                "lat": ("lat", lats, {"units": "degrees_north"}),
                "lon": ("lon", lons, {"units": "degrees_east"})},
        attrs={"source": "Mars Climate Database v6.2 (call_mcd via f2py)",
               "region": "Arcadia Planitia", "dust_scenario": args.scenario,
               "high_res_topography": hires, "perturbation": "none (mean values)"})
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    ds.to_netcdf(args.out)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
