"""Run the full preprocessing pipeline.

    python run_pipeline.py

Reads  data/raw/matches.csv and data/raw/deliveries.csv   (never modified)
Writes data/processed/cleaned_matches.csv, cleaned_deliveries.csv
       reports/data_quality_report.md, reports/analysis_summary.md
"""
from __future__ import annotations

import sys
import time

from src import config as cfg
from src.analysis_report import write_analysis_summary
from src.data_cleaning import run_pipeline


def main() -> int:
    start = time.time()
    print("IPL preprocessing pipeline")
    print("-" * 60)
    try:
        result = run_pipeline()
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}")
        return 1

    for key in ("matches_log", "deliveries_log"):
        lg = result[key]
        print(f"{lg.dataset:<11} rows: {lg.rows_before:>7,} -> {lg.rows_after:>7,} | "
              f"columns: {len(lg.columns_before)} -> {len(lg.columns_after)}")

    all_checks = [c for k in ("matches_log", "deliveries_log", "cross_log")
                  for c in result[k].checks]
    n_fail = sum(c.status == "FAIL" for c in all_checks)
    n_warn = sum(c.status == "WARN" for c in all_checks)
    print(f"Validation  : {len(all_checks)} checks, {n_fail} failed, {n_warn} warnings")
    for c in all_checks:
        if c.status in ("FAIL", "WARN"):
            print(f"  [{c.status}] {c.name}: {c.detail}")

    summary_path = write_analysis_summary()

    same = result["hashes_before"] == result["hashes_after"]
    print(f"Raw files   : {'unchanged' if same else 'CHANGED (!)'}")
    print(f"Saved       : {cfg.CLEAN_MATCHES.relative_to(cfg.ROOT_DIR)}")
    print(f"              {cfg.CLEAN_DELIVERIES.relative_to(cfg.ROOT_DIR)}")
    print(f"              {cfg.DATA_QUALITY_REPORT.relative_to(cfg.ROOT_DIR)}")
    print(f"              {summary_path.relative_to(cfg.ROOT_DIR)}")
    print(f"Done in {time.time() - start:.1f}s")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
