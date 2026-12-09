#!/usr/bin/env bash
# Reproduce everything from the included MCD extract (data/mcd_arcadia.nc).
#   conda env create -f environment.yml && conda activate mcd && ./run_all.sh
# To re-extract from the MCD first:  ./run_all.sh --extract [/path/to/MCD_6.2]
#   (default: the MCD_6.2 folder included in this package)
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--extract" ]; then
    MCD="${2:-MCD_6.2}"
    ./00_build_mcd_python.sh "$MCD"
    python 01_extract_mcd.py --mcd-root "$MCD"
fi
python 02_compute_bext.py --csv
python 03_gradient_3d.py
python 04_fig1_tau_angle_altitude.py
python 05_fig6_tau_exponential.py
# nadir-relative versions (off-nadir angle, 0 = straight down)
(cd fixed-angle-nadir-relative && python gradient_3d_nadir.py && python fig1_tau_nadir_altitude.py \
    && python fig6_tau_exponential_nadir.py && python max_tau_per_angle.py ../data/bext_arcadia.nc figures)
