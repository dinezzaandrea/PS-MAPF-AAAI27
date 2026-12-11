#!/bin/bash
#SBATCH --job-name=PS-MAPF-SAT
#SBATCH --partition=cpu-short
#SBATCH --output=logs/%x-%A_%a.out
#SBATCH --error=logs/%x-%A_%a.err
#SBATCH --time=00:05:00
#SBATCH --mem=10GB
#SBATCH --cpus-per-task=8
#SBATCH --array=0-94%8
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
if [[ -n "${PS_MAPF_ENV_SETUP:-}" ]]; then
    source "$PS_MAPF_ENV_SETUP"
fi
export PYTHONHASHSEED=0
export PYTHONUNBUFFERED=1
python -c 'import ortools; print("OR-Tools", ortools.__version__)'
python run_ablation.py --size "${GRID_SIZE:-8}" --task "$SLURM_ARRAY_TASK_ID" \
    --output "runs/${SLURM_ARRAY_JOB_ID}" --timeout 60 --workers "$SLURM_CPUS_PER_TASK"
