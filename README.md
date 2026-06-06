# CRT Backtesting Bot

A Python backtesting engine for the **Candle Range Theory (CRT)** strategy. Scans historical OHLCV data to detect CRT setups (C1 + C2), simulates trade execution, and produces a full trade log with performance report.

---

## ⚠️ Spread Disclaimer

**Spreads are not modelled in this bot.**

All entries, take-profits, and stop-losses are taken at their literal price levels — no spread is added to the entry side or subtracted from the TP/SL side. This means:

- Reported win rates and P&L figures are **pre-spread** and will be slightly optimistic compared to live execution.
- On tighter timeframes (e.g. 1MIN) or wider-spread instruments (e.g. XAUUSD), the real-world impact of spread on small TP setups can be meaningful.
- **Always factor in your broker's typical spread** when evaluating the results, especially for the 1MIN timeframe where TP distances are smallest.

---

## Setup

```bash
pip install -r requirements.txt
```

Requires Python 3.9+ and the packages listed in `requirements.txt` (`pandas`, `numpy`).

---

## Quick Start

### 1. Prepare your CSV data file

Drop your OHLCV CSV file into the project folder. The file must contain these columns (case-insensitive):

| Column | Description |
|---|---|
| `time` | Unix timestamp in **seconds** |
| `open` | Candle open price |
| `high` | Candle high price |
| `low` | Candle low price |
| `close` | Candle close price |

> Any instrument works — forex pairs, indices, commodities, crypto, equities. The bot is instrument-agnostic.

### 2. Run the bot

**Basic run using `config.py` defaults:**
```bash
python main.py
```

**Full run with CLI arguments (recommended):**
```bash
python main.py --csv EURUSD_1MIN.csv --pair EURUSD --timeframe 1MIN
```

Passing `--pair` and `--timeframe` is important — it tells the bot which filter values to load from `config.py` for the session hour block list and the TP distance cap.

---

## All CLI Arguments

All arguments are optional. When not passed, values fall back to whatever is set in `config.py`.

| Argument | Type | Description |
|---|---|---|
| `--csv` | string | Path to your OHLCV CSV file |
| `--pair` | string | Instrument name, e.g. `EURUSD`, `XAUUSD`, `NDX` |
| `--timeframe` | string | Timeframe label, e.g. `1MIN`, `15MIN`, `1H` |
| `--period` | int | Lookback candles for C1 range qualification |
| `--expiry` | int | Candles before a pending order is cancelled |
| `--risk` | float | Percent of capital risked per trade |
| `--capital` | float | Starting capital |

---

## Outputs

All output files are saved to the `backtest and tradinglog/` folder, named by instrument and timeframe automatically.

| File | Example Name | Description |
|---|---|---|
| Trade log | `trade_log_EURUSD_1MIN.csv` | Every signal with entry, TP, SL, outcome, P&L, and filter audit columns |
| Report | `backtest_report_EURUSD_1MIN.txt` | Summary statistics: win rate, profit factor, drawdown, streaks, filter rejection counts |

---

## Strategy Logic

| Step | Rule |
|---|---|
| **C1** | Candle whose range is ≥ the average range of the prior N candles. Bullish C1 (close > open) → SELL setup. Bearish C1 (close < open) → BUY setup. Doji skipped. |
| **C2 Search** | Candles after C1 are scanned. Any candle whose body closes outside C1's body range immediately invalidates the C1. |
| **C2 Valid (SELL)** | Wick purges above C1's high. Closes back inside C1's body in the upper half (premium zone). Opens within gap tolerance of C1's close. |
| **C2 Valid (BUY)** | Wick purges below C1's low. Closes back inside C1's body in the lower half (discount zone). Opens within gap tolerance of C1's close. |
| **Entry** | Limit order placed at C2's close price |
| **Take Profit** | C1's open price |
| **Stop Loss** | Entry ± (TP distance ÷ 2) — always a fixed **1:2 RR** |
| **Cancel A** | TP level is reached before the limit order fills |
| **Cancel B** | `MAX_CANDLES_EXPIRY` candles elapse without the order being filled |

---

## Filters

Two independent filters can be toggled on or off in `config.py`. Each can be `True` or `False` without affecting the other.

### Filter 1 — TP Distance Cap (`USE_TP_CAP`)

Rejects C2 setups where the distance from entry to TP exceeds a configured threshold for the instrument and timeframe. The C1 itself is not discarded — the bot continues searching for a later C2 with a smaller TP distance that passes the cap.

**Why it matters:** Analysis across trade logs showed that setups with a large TP distance win at 27–35%, while small TP setups win at 48–67%. The gap is 18–34 percentage points depending on timeframe. Large C1 candles produce too much noise for price to reliably travel back to C1's open.

**To enable:** set `USE_TP_CAP = True` in `config.py`  
**To disable:** set `USE_TP_CAP = False` — the bot behaves exactly as if this filter never existed

Cap values are stored in the `TP_CAP` dictionary, keyed as `"INSTRUMENT_TIMEFRAME"`:

```python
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
}
```

Values above are the **33rd percentile** of historical TP distances from your own trade logs. If an instrument+timeframe key is not found, `TP_CAP_DEFAULT` is used (default `0.0`, meaning no cap).

**To add a new instrument:**
```python
TP_CAP["BTCUSD_1MIN"] = 50.0
```

---

### Filter 2 — Session Hour Block (`USE_SESSION_FILTER`)

Discards a C1 immediately — before any C2 search — if the UTC hour the C1 formed in is on the block list for that instrument. This removes entire clusters of losing setups that repeat consistently at specific hours.

**Why it matters:** Losing streaks cluster at predictable UTC hours for each instrument. The worst hours identified in trade log analysis include: EURUSD at 07:00 UTC (13.5% win rate), GBPUSD at 11:00 UTC (22.2%), USDJPY at 14:00 UTC (26.8%), and others. Blocking these hours removes the majority of losing streaks without changing any strategy logic.

**To enable:** set `USE_SESSION_FILTER = True` in `config.py`  
**To disable:** set `USE_SESSION_FILTER = False` — all hours are treated equally, original behaviour

Blocked hours are stored in the `BLOCKED_HOURS` dictionary, also keyed as `"INSTRUMENT_TIMEFRAME"`:

```python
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
}
```

All hours are **UTC**. If an instrument+timeframe key is not found, `BLOCKED_HOURS_DEFAULT` is used (default `[]`, meaning no hours blocked).

**To add a new instrument:**
```python
BLOCKED_HOURS["BTCUSD_1MIN"] = [0, 1, 2, 3]
```

---

### Filter Combinations

| `USE_SESSION_FILTER` | `USE_TP_CAP` | Behaviour |
|---|---|---|
| `False` | `False` | Original strategy — no filters applied |
| `True` | `False` | Only bad-hour C1s removed |
| `False` | `True` | Only oversized-TP C2s removed |
| `True` | `True` | Both filters active (recommended) |

---

## Running Backtests with PowerShell

### Option A — Single Instrument (Manual)

Pass the CSV filename, pair name, and timeframe directly on the command line:

```powershell
python main.py --csv "OANDA_EURUSD, 1_c6c97.csv" --pair EURUSD --timeframe 1MIN
```

```powershell
python main.py --csv "OANDA_XAUUSD, 15_abc12.csv" --pair XAUUSD --timeframe 15MIN
```

Use this when you want to test one specific file. The `--csv` value must match the exact filename (including any spaces or special characters) in your project folder.

Alternatively, you can skip the CLI argument entirely and just edit `CSV_FILE` in `config.py` before running:
```python
# config.py
CSV_FILE = "OANDA_XAUUSD, 15_abc12.csv"
```
Then simply run `python main.py --pair XAUUSD --timeframe 15MIN`.

---

### Option B — Multiple Instruments in One Command (Batch)

Run all your backtest files back-to-back in a single PowerShell command using a semicolon-separated chain:

```powershell
python main.py --csv "OANDA_EURUSD, 1_c6c97.csv"  --pair EURUSD  --timeframe 1MIN  ; `
python main.py --csv "OANDA_EURUSD, 15_def34.csv" --pair EURUSD  --timeframe 15MIN ; `
python main.py --csv "OANDA_XAUUSD, 1_ghi56.csv"  --pair XAUUSD  --timeframe 1MIN  ; `
python main.py --csv "OANDA_XAUUSD, 15_jkl78.csv" --pair XAUUSD  --timeframe 15MIN ; `
python main.py --csv "OANDA_USDJPY, 1_mno90.csv"  --pair USDJPY  --timeframe 1MIN  ; `
python main.py --csv "OANDA_USDJPY, 15_pqr12.csv" --pair USDJPY  --timeframe 15MIN
```

> The backtick `` ` `` at the end of each line is PowerShell's line-continuation character. The last line has no backtick. Each instrument runs sequentially and writes its own separate trade log and report file.

---

### Option C — PowerShell Script File (Reusable Batch Runner)

Save your batch as a `.ps1` script so you can re-run the whole suite any time:

**`run_all.ps1`**
```powershell
Write-Host "=== CRT Backtest Suite ===" -ForegroundColor Cyan

python main.py --csv "OANDA_EURUSD, 1_c6c97.csv"  --pair EURUSD  --timeframe 1MIN
python main.py --csv "OANDA_EURUSD, 15_def34.csv" --pair EURUSD  --timeframe 15MIN
python main.py --csv "OANDA_XAUUSD, 1_ghi56.csv"  --pair XAUUSD  --timeframe 1MIN
python main.py --csv "OANDA_XAUUSD, 15_jkl78.csv" --pair XAUUSD  --timeframe 15MIN
python main.py --csv "OANDA_USDJPY, 1_mno90.csv"  --pair USDJPY  --timeframe 1MIN
python main.py --csv "OANDA_USDJPY, 15_pqr12.csv" --pair USDJPY  --timeframe 15MIN
python main.py --csv "OANDA_GBPUSD, 1_stu34.csv"  --pair GBPUSD  --timeframe 1MIN
python main.py --csv "OANDA_GBPUSD, 15_vwx56.csv" --pair GBPUSD  --timeframe 15MIN

Write-Host "=== All backtests complete ===" -ForegroundColor Green
```

Run it from PowerShell:
```powershell
.\run_all.ps1
```

If you get a permissions error, allow script execution first:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

---

## Config Reference

All parameters live in `config.py`. No other file needs to be edited for a standard run.

```python
# ── Data ──────────────────────────────────────────────────────
CSV_FILE = "OANDA_EURUSD, 1_c6c97.csv"   # Backtest data file to use

# ── Strategy ──────────────────────────────────────────────────
AVG_RANGE_PERIOD   = 20     # Lookback candles for C1 qualification
GAP_TOLERANCE_PCT  = 0.05   # C2 open must be within 5% of C1 range from C1 close

# ── Order Management ──────────────────────────────────────────
MAX_CANDLES_EXPIRY = 15     # Candles before a pending order is cancelled

# ── Capital Management ─────────────────────────────────────────
INITIAL_CAPITAL    = 100_000.0
RISK_PER_TRADE_PCT = 1.0    # % risked per trade. Win = +2R, Loss = -1R.

# ── Filters ───────────────────────────────────────────────────
USE_TP_CAP         = True   # True = cap active | False = original behaviour
USE_SESSION_FILTER = True   # True = hour block active | False = original behaviour
```

---

## Project Structure

```
├── main.py          # Entry point — run this
├── config.py        # All parameters, filter values, and instrument data
├── strategy.py      # C1/C2 detection and signal generation
├── backtest.py      # Trade simulation engine
├── data_loader.py   # CSV parsing and validation
├── report.py        # Statistics, equity curve, trade log export
├── requirements.txt # pandas, numpy
└── backtest and tradinglog/
    ├── trade_log_EURUSD_1MIN.csv
    ├── backtest_report_EURUSD_1MIN.txt
    └── ...
```