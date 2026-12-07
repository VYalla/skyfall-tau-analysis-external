#!/usr/bin/env bash
# Reproduce everything from the included MCD extract (data/mcd_arcadia.nc).
#   conda env create -f environment.yml && conda activate mcd && ./run_all.sh
# To re-extract from the MCD first:  ./run_all.sh --extract /path/to/MCD_6.2
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--extract" ]; then
    ./00_build_mcd_python.sh "$2"
    python 01_extract_mcd.py --mcd-root "$2"
fi
python 02_compute_bext.py
python 03_gradient_3d.py
python 04_fig1_tau_angle_altitude.py
python 05_fig6_tau_exponential.py
