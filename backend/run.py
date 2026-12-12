"""CLI entry point.

  python run.py --bills ../test/bills --level1-template ../test/csv/level1.csv \
                --level2-template ../test/csv/level2.csv --out-dir ../output
"""
import argparse
import logging
import sys
from pathlib import Path

from billdecoder.config import ConfigError, load_config
from billdecoder.llm import LLM
from billdecoder.pipeline import align_to_images, make_templates, read_csv, run


def main():
    ap = argparse.ArgumentParser(description="Utility Bill Decoder")
    ap.add_argument("--bills", required=True, type=Path, help="folder of bill images")
    ap.add_argument("--level1-template", type=Path, help="level1.csv template (bill_id,json)")
    ap.add_argument("--level2-template", type=Path, help="level2.csv template")
    ap.add_argument("--out-dir", type=Path, default=Path("output"))
    ap.add_argument("--cache-dir", type=Path, default=Path(".cache"))
    ap.add_argument("--use-available-images", action="store_true",
                    help="only process bill images that exist; reuse the template's questions for them")
    ap.add_argument("--no-cache", action="store_true", help="ignore cached results")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    try:
        cfg = load_config()
    except ConfigError as e:
        sys.exit(f"Configuration error: {e}")
    if args.no_cache:
        import shutil
        shutil.rmtree(args.cache_dir, ignore_errors=True)
    if args.level1_template and args.level2_template:
        l1, l2 = read_csv(args.level1_template), read_csv(args.level2_template)
        if args.use_available_images:
            l1, l2 = align_to_images(args.bills, l1, l2)
    else:  # no templates (e.g. training folder): build them with sample questions
        l1, l2 = make_templates(args.bills)
    run(LLM(cfg), args.bills, l1, l2, args.out_dir, args.cache_dir, cfg.model, cfg.max_workers)


if __name__ == "__main__":
    main()