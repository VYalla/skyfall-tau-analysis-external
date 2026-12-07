#!/usr/bin/env bash
# Build the Python interface (fmcd) to the Mars Climate Database v6.2 Fortran
# code. Only needed for step 01 (re-extracting the data from the MCD); steps
# 02-05 run from the included data/mcd_arcadia.nc without it.
#
#   conda activate mcd
#   ./00_build_mcd_python.sh /path/to/MCD_6.2
#
# Differences from the MCD's own interfaces/python/fmcd_gfortran.sh:
#   * NetCDF comes from the active conda env ($CONDA_PREFIX)
#   * numpy >= 2 has no distutils, so f2py uses the meson backend
#   * no -ffree-form flag (it breaks the fixed-form wrappers f2py generates)
set -euo pipefail

MCD_ROOT=$(realpath "${1:-${MCD_ROOT:-./MCD_6.2}}")
SRC="$MCD_ROOT/mcd/MCD.F90"
OUT="$MCD_ROOT/mcd/interfaces/python"
NETCDF=${CONDA_PREFIX:?"activate the mcd conda env first (conda env create -f environment.yml)"}
[ -f "$SRC" ] || { echo "not found: $SRC (pass the MCD_6.2 folder as the argument)"; exit 1; }

cd "$OUT"
rm -f fmcd.pyf fmcd.log tmp.MCD.F90
# remove '!' comments that confuse f2py (same edit as the MCD script)
sed "s/\!\!'/'/g" "$SRC" | sed "s/\!'/'/g" | sed "s/\!/\n\!/g" > tmp.MCD.F90
f2py -h fmcd.pyf -m fmcd tmp.MCD.F90 > fmcd.log 2>&1
f2py -c fmcd.pyf -m fmcd tmp.MCD.F90 --backend meson \
    -L"$NETCDF/lib" -lnetcdff -lnetcdf -lm -I"$NETCDF/include" \
    --f90flags="-fPIC -ffree-line-length-none" >> fmcd.log 2>&1 \
    || { echo "build failed, see $OUT/fmcd.log"; exit 1; }
rm -f tmp.MCD.F90
python -c "import sys; sys.path.insert(0, '.'); from fmcd import mcd; print('fmcd OK:', mcd.call_mcd.__name__)"
echo "built $(ls "$OUT"/fmcd*.so)"
