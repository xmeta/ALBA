#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/simulation"
python3 -m unittest test_constraints -v |& tee "$ROOT/results/constraint_test_log.txt"
python3 test_model.py | tee "$ROOT/results/baseline_test_log.txt"
python3 constraint_report.py > "$ROOT/results/constraint_console.txt"
python3 run_all.py > "$ROOT/results/run_console.txt"
python3 optimize_balancer.py > "$ROOT/results/balancer_optimization_log.txt"
python3 optimize_drive.py > "$ROOT/results/drive_optimization_log.txt"
python3 -m py_compile alba2_model.py test_constraints.py test_model.py run_all.py optimize_drive.py optimize_balancer.py constraint_report.py
printf 'ALBA-2 validation completed; physical release gates remain OPEN.\n'
