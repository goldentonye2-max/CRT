# ═══════════════════════════════════════════════════════════════
#  CRT Backtesting Bot — config.py
#  Edit all your parameters here. No other file needs touching.
# ═══════════════════════════════════════════════════════════════

# ── Data ─────────────────────────────────────────────────────────
CSV_FILE = "OANDA_EURUSD, 1_c6c97.csv"           # Path to your OHLCV CSV file

# ── Strategy ─────────────────────────────────────────────────────
AVG_RANGE_PERIOD   = 20      # Lookback candles for C1 range qualification
GAP_TOLERANCE_PCT  = 0.05    # C2 open must be within 5% of C1 range from C1 close

# ── Order Management ─────────────────────────────────────────────
MAX_CANDLES_EXPIRY = 15      # Candles before pending order is cancelled

# ── Capital Management ────────────────────────────────────────────
INITIAL_CAPITAL    = 100_000.0
RISK_PER_TRADE_PCT = 1.0     # % of capital risked per trade (Win=+2R, Loss=-1R)

# ── Output ────────────────────────────────────────────────────────
OUTPUT_FOLDER  = "backtest and tradinglog"
TRADE_LOG_FILE = "trade_log.csv"
REPORT_FILE    = "backtest_report.txt"


# ═══════════════════════════════════════════════════════════════
#  FILTER 1 — MAXIMUM TP DISTANCE CAP
# ═══════════════════════════════════════════════════════════════
#
#  WHAT IT DOES:
#    After a valid C2 is found, the bot calculates TP distance.
#    If that distance exceeds the cap for this instrument, the
#    setup is rejected. The bot keeps searching for another C2
#    for the same C1 — it does not discard the C1 entirely.
#
#  WHY IT WORKS:
#    Data across 12 trade logs proved that small TP setups win
#    at 60-67% (15MIN) and 48-55% (1MIN). Large TP setups win
#    at only 27-35%. The gap is 18-34 percentage points.
#    Large C1 candles make price travel too far to reach C1 open —
#    market noise kills the trade before it arrives.
#
#  HOW TO USE:
#    Set USE_TP_CAP = True  to enforce the cap.
#    Set USE_TP_CAP = False to disable — bot runs like original.
#    Values below are the 33rd percentile of historical TP
#    distances from your own trade logs (1MIN and 15MIN).
#
# ───────────────────────────────────────────────────────────────

USE_TP_CAP = True    # True = active | False = disabled (original behaviour)

# Cap values per instrument per timeframe.
# Key format: "INSTRUMENT_TIMEFRAME" — must match your --pair and --timeframe args.
#
#   Instrument | Timeframe | Cap value  | Source
#   -----------+-----------+------------+-----------------------------
#   EURUSD     | 1MIN      | 0.00008    | 33rd pct of 636 1MIN trades
#   EURUSD     | 15MIN     | 0.00032    | 33rd pct of 1147 15MIN trades
#   XAUUSD     | 1MIN      | 1.24       | 33rd pct of 1100 1MIN trades
#   XAUUSD     | 15MIN     | 3.55       | 33rd pct of 1100 15MIN trades
#   USDJPY     | 1MIN      | 0.012      | 33rd pct of 871 1MIN trades
#   USDJPY     | 15MIN     | 0.051      | 33rd pct of 1156 15MIN trades
#   GBPUSD     | 1MIN      | 0.00012    | 33rd pct of 946 1MIN trades
#   GBPUSD     | 15MIN     | 0.00038    | 33rd pct of 1159 15MIN trades
#   NDX        | 1MIN      | 7.41       | 33rd pct of 868 1MIN trades
#   NDX        | 15MIN     | 24.98      | 33rd pct of 974 15MIN trades
#   SPY        | 1MIN      | 0.16       | 33rd pct of 711 1MIN trades
#   SPY        | 15MIN     | 0.48       | 33rd pct of 1005 15MIN trades

TP_CAP = {
    "EURUSD_1MIN":   0.00008,
    "EURUSD_15MIN":  0.00032,
    "XAUUSD_1MIN":   1.24,
    "XAUUSD_15MIN":  3.55,
    "USDJPY_1MIN":   0.012,
    "USDJPY_15MIN":  0.051,
    "GBPUSD_1MIN":   0.00012,
    "GBPUSD_15MIN":  0.00038,
    "NDX_1MIN":      7.41,
    "NDX_15MIN":     24.98,
    "SPY_1MIN":      0.16,
    "SPY_15MIN":     0.48,
    # Add more below e.g. "BTCUSD_1MIN": 50.0
}

# Fallback if instrument+timeframe not found above. 0.0 = no cap.
TP_CAP_DEFAULT = 0.0


# ═══════════════════════════════════════════════════════════════
#  FILTER 2 — SESSION HOUR BLOCK LIST
# ═══════════════════════════════════════════════════════════════
#
#  WHAT IT DOES:
#    Before searching for C2, the bot checks what UTC hour the
#    C1 candle formed in. If that hour is in the block list for
#    this instrument, the C1 is immediately discarded — no C2
#    search, no signal generated.
#
#  WHY IT WORKS:
#    Losing streaks cluster in specific hours for each instrument
#    and repeat consistently across the full dataset. Blocking
#    them removes the majority of losing streaks without changing
#    any strategy logic.
#
#    Worst hours from trade log analysis:
#      EURUSD  07:00 UTC  13.5% win rate (1MIN)
#      GBPUSD  11:00 UTC  22.2% win rate (1MIN)
#      USDJPY  14:00 UTC  26.8% win rate (1MIN)
#      EURUSD  20:00 UTC  13.3% win rate (15MIN)
#      GBPUSD  17:00 UTC  15.4% win rate (15MIN)
#
#  HOW TO USE:
#    Set USE_SESSION_FILTER = True  to enforce blocked hours.
#    Set USE_SESSION_FILTER = False to disable — original behaviour.
#    All hours are UTC. Add or remove hours to tune per instrument.
#    Empty list [] means no hours blocked for that instrument.
#
# ───────────────────────────────────────────────────────────────

USE_SESSION_FILTER = True    # True = active | False = disabled (original behaviour)

# Blocked UTC hours per instrument per timeframe.
# Key format: "INSTRUMENT_TIMEFRAME" — must match --pair and --timeframe args.
#
#   Instrument | Timeframe | Blocked hours (UTC)    | Worst WR seen
#   -----------+-----------+------------------------+--------------
#   EURUSD     | 1MIN      | 7, 10, 13, 16, 18      | 13.5% (h07)
#   EURUSD     | 15MIN     | 16, 17, 19, 20         | 13.3% (h20)
#   XAUUSD     | 1MIN      | 8, 16, 17, 18          | 26.0% (h08)
#   XAUUSD     | 15MIN     | 4, 20, 21, 22          | 18.2% (h04)
#   USDJPY     | 1MIN      | 7, 14, 19              | 26.8% (h14)
#   USDJPY     | 15MIN     | 2, 5, 9, 17            | 23.5% (h17)
#   GBPUSD     | 1MIN      | 8, 11, 12, 17, 22      | 22.2% (h11)
#   GBPUSD     | 15MIN     | 12, 17, 19, 22, 23     | 15.4% (h17)
#   NDX        | 1MIN      | 17, 19                 | 31.1% (h17)
#   NDX        | 15MIN     | 16, 18                 | 33.0% (h18)
#   SPY        | 1MIN      | 16, 18                 | 38.0% (h18)
#   SPY        | 15MIN     | 16, 18                 | 32.8% (h16)

BLOCKED_HOURS = {
    "EURUSD_1MIN":  [7, 10, 13, 16, 18],
    "EURUSD_15MIN": [16, 17, 19, 20],
    "XAUUSD_1MIN":  [8, 16, 17, 18],
    "XAUUSD_15MIN": [4, 20, 21, 22],
    "USDJPY_1MIN":  [7, 14, 19],
    "USDJPY_15MIN": [2, 5, 9, 17],
    "GBPUSD_1MIN":  [8, 11, 12, 17, 22],
    "GBPUSD_15MIN": [12, 17, 19, 22, 23],
    "NDX_1MIN":     [17, 19],
    "NDX_15MIN":    [16, 18],
    "SPY_1MIN":     [16, 18],
    "SPY_15MIN":    [16, 18],
    # Add more below e.g. "BTCUSD_1MIN": [0, 1, 2, 3]
}

# Fallback if instrument+timeframe not found above. [] = no hours blocked.
BLOCKED_HOURS_DEFAULT = []
