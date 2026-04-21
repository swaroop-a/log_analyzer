"""
AI Log Analyzer — main entry point.

Usage:
  python main.py --log_file logs.txt
  python main.py --log_file logs.txt --live
  python main.py --log_file logs.txt --error_type KeyError
  python main.py --log_file logs.txt --provider mock
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from config import MAX_ERRORS_PER_FILE
from input.log_input_handler import load_log_file
from input.log_splitter import split_logs
from input.log_watcher import run_live_monitor
from filters.error_filter import filter_errors
from parser.log_parser import parse_log_chunk
from llm.llm_client import get_llm_client
from graph import run_pipeline
from utils.logger import get_logger

logger = get_logger()

# Deduplication across errors in one run
_seen_signatures: set[str] = set()


def _print_result(result: dict) -> None:
    sep = "═" * 70
    print(f"\n{sep}")
    print(f"  ERROR   : {result.get('error', '')}")
    print(f"  FILE    : {result.get('file', '')}:{result.get('line', '')}")
    print(f"  CAUSE   : {result.get('root_cause', '')}")
    print(f"  FIX     : {result.get('fix', '')[:300]}")
    if result.get("diff"):
        print(f"\n  DIFF:\n{result['diff']}")
    print(f"\n  CONFIDENCE : {result.get('confidence', 0)}")
    print(f"  RISK       : {result.get('risk', '')}")
    print(f"  SAFE       : {result.get('safe', True)}")
    print(f"  VALIDATED  : {result.get('validation_passed', False)}")
    if result.get("from_cache"):
        print("  [FROM CACHE]")
    print(sep)


def process_chunk(
    chunk: str,
    llm,
    error_type_filter: list[str] | None,
) -> dict | None:
    """Parse, filter, deduplicate, and run pipeline on one log chunk."""
    from cache.cache_manager import generate_error_signature

    parsed = parse_log_chunk(chunk)

    # Filter
    if not filter_errors(parsed, error_type_filter):
        return None

    # Deduplicate
    sig = generate_error_signature(parsed.error_type, parsed.message, chunk[:200])
    if sig in _seen_signatures:
        logger.info(f"Duplicate error skipped: sig={sig}")
        return None
    _seen_signatures.add(sig)

    logger.info(f"Processing error: {parsed.error_type} in {parsed.file}")
    result = run_pipeline(parsed, llm)
    return result


def run_batch(
    log_file: str,
    error_type_filter: list[str] | None,
    llm,
) -> list[dict]:
    log_input = load_log_file(log_file)
    chunks = split_logs(log_input.raw_log)
    logger.info(f"Found {len(chunks)} error block(s); processing up to {MAX_ERRORS_PER_FILE}")

    results = []
    for chunk in chunks[:MAX_ERRORS_PER_FILE]:
        print(f"\n🔍 Analyzing error block:\n{chunk[:500]}...\n")
        result = process_chunk(chunk, llm, error_type_filter)
        if result:
            _print_result(result)
            results.append(result)

    return results


def run_live(
    log_file: str,
    error_type_filter: list[str] | None,
    llm,
) -> None:
    print(f"\n👁  Live monitoring: {log_file}  (Ctrl+C to stop)\n")
    try:
        for chunk in run_live_monitor(log_file):
            result = process_chunk(chunk, llm, error_type_filter)
            if result:
                _print_result(result)
    except KeyboardInterrupt:
        print("\nLive monitor stopped.")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Log Analyzer")
    parser.add_argument("--log_file", required=True, help="Path to the log file")
    parser.add_argument("--live", action="store_true", help="Enable live monitoring mode")
    parser.add_argument("--error_type", help="Filter by error type (e.g. KeyError)")
    parser.add_argument(
        "--provider",
        default=None,
        help="LLM provider: groq | mock (default: from .env)",
    )
    parser.add_argument("--output_json", help="Optional: write results to a JSON file")
    args = parser.parse_args()

    error_type_filter = [args.error_type] if args.error_type else None
    llm = get_llm_client(args.provider)

    if args.live:
        run_live(args.log_file, error_type_filter, llm)
    else:
        results = run_batch(args.log_file, error_type_filter, llm)
        if args.output_json:
            Path(args.output_json).write_text(
                json.dumps(results, indent=2, default=str), encoding="utf-8"
            )
            print(f"\nResults written to {args.output_json}")

        print(f"\n✅ Processed {len(results)} error(s).")


if __name__ == "__main__":
    main()
