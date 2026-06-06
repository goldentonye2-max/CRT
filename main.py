# ═══════════════════════════════════════════════════════════════
#  CRT Backtesting Bot — main.py
#  Entry point. Run this file.
# ═══════════════════════════════════════════════════════════════
#
#  USAGE:
#    python main.py --csv EURUSD_1MIN.csv --pair EURUSD --timeframe 1MIN
#    python main.py --csv XAUUSD_15MIN.csv --pair XAUUSD --timeframe 15MIN
#
#  FILTERS (toggle in config.py):
#    USE_TP_CAP         = True/False   Max TP distance per instrument
#    USE_SESSION_FILTER = True/False   Block worst UTC hours per instrument
#
#  CLI ARGUMENTS (all optional — override config.py values):
#    --csv        Path to OHLCV CSV file
#    --pair       Instrument name  e.g. EURUSD, XAUUSD, USDJPY
#    --timeframe  Timeframe label  e.g. 1MIN, 15MIN, 1H
#    --period     AVG_RANGE_PERIOD
#    --expiry     MAX_CANDLES_EXPIRY
#    --risk       RISK_PER_TRADE_PCT
#    --capital    INITIAL_CAPITAL
# ═══════════════════════════════════════════════════════════════

import argparse
import sys

import config
from data_loader import load_csv
from strategy    import generate_signals
from backtest    import simulate
from report      import build_report, save_trade_log


def parse_args():
    p = argparse.ArgumentParser(description="CRT Backtesting Bot")
    p.add_argument('--csv',       type=str,   default=None)
    p.add_argument('--pair',      type=str,   default=None)
    p.add_argument('--timeframe', type=str,   default=None)
    p.add_argument('--period',    type=int,   default=None)
    p.add_argument('--expiry',    type=int,   default=None)
    p.add_argument('--risk',      type=float, default=None)
    p.add_argument('--capital',   type=float, default=None)
    return p.parse_args()


def apply_cli_overrides(args) -> None:
    if args.csv     is not None: config.CSV_FILE           = args.csv
    if args.period  is not None: config.AVG_RANGE_PERIOD   = args.period
    if args.expiry  is not None: config.MAX_CANDLES_EXPIRY = args.expiry
    if args.risk    is not None: config.RISK_PER_TRADE_PCT = args.risk
    if args.capital is not None: config.INITIAL_CAPITAL    = args.capital


def build_output_names(pair: str, timeframe: str) -> tuple[str, str]:
    import os
    os.makedirs(config.OUTPUT_FOLDER, exist_ok=True)
    parts  = [p.upper() for p in [pair, timeframe] if p]
    suffix = "_" + "_".join(parts) if parts else ""
    log    = os.path.join(config.OUTPUT_FOLDER, f"trade_log{suffix}.csv")
    report = os.path.join(config.OUTPUT_FOLDER, f"backtest_report{suffix}.txt")
    return log, report


def _filter_status() -> str:
    """One-line summary of active filters for the header."""
    parts = []
    if config.USE_SESSION_FILTER:
        parts.append("SessionHours=ON")
    else:
        parts.append("SessionHours=OFF")
    if config.USE_TP_CAP:
        parts.append("TPCap=ON")
    else:
        parts.append("TPCap=OFF")
    return "  |  ".join(parts)


def _resolve_tp_cap_value(pair: str, timeframe: str) -> float:
    if not config.USE_TP_CAP:
        return 0.0
    key = f"{pair.upper()}_{timeframe.upper()}"
    return config.TP_CAP.get(key, config.TP_CAP_DEFAULT)


def _resolve_blocked_hours(pair: str, timeframe: str) -> list:
    if not config.USE_SESSION_FILTER:
        return []
    key = f"{pair.upper()}_{timeframe.upper()}"
    return config.BLOCKED_HOURS.get(key, config.BLOCKED_HOURS_DEFAULT)


def print_header(pair: str, timeframe: str,
                 trade_log: str, report_file: str) -> None:
    label = "  |  ".join(p.upper() for p in [pair, timeframe] if p)
    bar   = "─" * 54
    tp_val   = _resolve_tp_cap_value(pair, timeframe)
    blk_hrs  = _resolve_blocked_hours(pair, timeframe)

    print(f"\n{bar}")
    print(f"  CRT Backtesting Bot" + (f"  [{label}]" if label else ""))
    print(f"{bar}")
    print(f"  File         : {config.CSV_FILE}")
    print(f"  Period       : {config.AVG_RANGE_PERIOD} candles")
    print(f"  Expiry       : {config.MAX_CANDLES_EXPIRY} candles")
    print(f"  Risk         : {config.RISK_PER_TRADE_PCT}%  (SL=1R, TP=2R)")
    print(f"  Capital      : {config.INITIAL_CAPITAL:,.2f}")
    print(f"  Filters      : {_filter_status()}")
    if config.USE_TP_CAP:
        print(f"  TP Cap       : {tp_val if tp_val > 0 else 'not set for this instrument'}")
    if config.USE_SESSION_FILTER:
        hrs = blk_hrs if blk_hrs else 'none for this instrument'
        print(f"  Blocked hrs  : {hrs} UTC")
    print(f"  Trade log    : {trade_log}")
    print(f"  Report       : {report_file}")
    print(f"{bar}\n")


def main():
    args = parse_args()
    apply_cli_overrides(args)

    pair      = args.pair      or ""
    timeframe = args.timeframe or ""

    trade_log_file, report_file = build_output_names(pair, timeframe)
    print_header(pair, timeframe, trade_log_file, report_file)

    # ── Step 1: Load Data ─────────────────────────────────────────
    print("  [1/4] Loading data ...", end="  ", flush=True)
    try:
        df = load_csv(config.CSV_FILE)
    except FileNotFoundError:
        print(f"\n  ERROR: File not found: {config.CSV_FILE}")
        sys.exit(1)
    except ValueError as e:
        print(f"\n  ERROR: {e}")
        sys.exit(1)

    print(f"  {len(df):,} candles")
    print(f"         Range: {df['datetime'].iloc[0]}  ->  {df['datetime'].iloc[-1]}")

    # ── Step 2: Generate Signals ──────────────────────────────────
    print("\n  [2/4] Scanning for CRT signals ...", end="  ", flush=True)
    signals, filter_stats = generate_signals(df, pair=pair, timeframe=timeframe)
    print(f"  {len(signals)} signals generated")

    # Print filter rejection summary
    total_c1 = filter_stats['total_c1_candidates']
    rej_sess  = filter_stats['rejected_session_hour']
    rej_tp    = filter_stats['rejected_tp_cap']
    passed    = filter_stats['signals_generated']

    print(f"\n         C1 candidates       : {total_c1:,}")
    if config.USE_SESSION_FILTER:
        pct = rej_sess / total_c1 * 100 if total_c1 > 0 else 0
        print(f"         Rejected (hour)      : {rej_sess:,}  ({pct:.1f}%)")
    else:
        print(f"         Session filter       : OFF")
    if config.USE_TP_CAP:
        pct = rej_tp / total_c1 * 100 if total_c1 > 0 else 0
        print(f"         Rejected (TP cap)    : {rej_tp:,}  ({pct:.1f}%)")
    else:
        print(f"         TP cap filter        : OFF")
    print(f"         Signals through      : {passed:,}")

    if not signals:
        print(
            "\n  No signals found after filters.\n"
            "  Try: lowering --period, or set USE_TP_CAP=False / USE_SESSION_FILTER=False\n"
            "  to confirm the base strategy still finds signals on this data.\n"
        )
        sys.exit(0)

    buy_sigs  = sum(1 for s in signals if s.direction == 'BUY')
    sell_sigs = sum(1 for s in signals if s.direction == 'SELL')
    print(f"\n         {sell_sigs} SELL  |  {buy_sigs} BUY")

    # ── Step 3: Simulate Trades ───────────────────────────────────
    print("\n  [3/4] Simulating trades ...", end="  ", flush=True)
    trades = simulate(df, signals)
    filled = sum(1 for t in trades if t.outcome in ('WIN', 'LOSS'))
    print(f"  {len(trades)} trades  ({filled} filled)")

    # ── Step 4: Report & Save ─────────────────────────────────────
    print("\n  [4/4] Building report ...\n")
    report = build_report(trades, pair=pair, timeframe=timeframe,
                          filter_stats=filter_stats)
    print(report)

    print()
    save_trade_log(trades, trade_log_file)
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"  Report  ->  {report_file}\n")


if __name__ == "__main__":
    main()
