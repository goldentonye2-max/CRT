# ═══════════════════════════════════════════════════════════════
#  CRT Backtesting Bot — strategy.py
#  C1 detection, C2 detection, signal generation
# ═══════════════════════════════════════════════════════════════
#
#  STRATEGY RULES (unchanged)
#  ──────────────
#  C1: Range >= avg of prior N candles. Bullish=SELL, Bearish=BUY.
#  C2: Wicks beyond C1 high/low, closes inside C1 body in correct half.
#  Entry: C2 close | TP: C1 open | SL: entry +/- tp_dist/2 (1:2 RR)
#
#  FILTERS (configured in config.py)
#  ──────────────
#  USE_SESSION_FILTER : blocks C1s that form in specified UTC hours
#  USE_TP_CAP         : rejects C2s where TP distance exceeds the cap
#
#  Both filters are independent. Either can be True or False.
#  When False, the bot runs exactly like the original.
# ═══════════════════════════════════════════════════════════════

from __future__ import annotations
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

import config


# ── Data Structures ───────────────────────────────────────────────────────────

@dataclass
class Signal:
    """One fully qualified CRT trade signal."""
    c1_idx:    int
    c2_idx:    int
    direction: str           # 'SELL' | 'BUY'
    entry:     float
    tp:        float
    sl:        float
    tp_dist:   float
    c1_time:   pd.Timestamp
    c2_time:   pd.Timestamp
    c1_open:   float
    c1_close:  float
    c1_high:   float
    c1_low:    float
    # ── Filter audit fields (written to trade log) ────────────
    c1_hour:        int   = 0      # UTC hour C1 formed in
    session_blocked: bool = False  # True if this hour is in block list
    tp_cap_applied:  bool = False  # True if TP cap filter is active
    tp_cap_value:    float = 0.0   # The cap threshold used


# ── Helpers ───────────────────────────────────────────────────────────────────

def _avg_range(df: pd.DataFrame, before_idx: int, period: int) -> float:
    start = before_idx - period
    if start < 0:
        return np.nan
    ranges = df['high'].iloc[start:before_idx] - df['low'].iloc[start:before_idx]
    return float(ranges.mean())


def _body_outside(candle: pd.Series, body_lo: float, body_hi: float) -> bool:
    return (
        candle['open']  < body_lo or candle['open']  > body_hi or
        candle['close'] < body_lo or candle['close'] > body_hi
    )


def _check_c2_bullish(c1: pd.Series, c2: pd.Series,
                       c1_body_lo: float, c1_body_hi: float,
                       c1_mid: float, tolerance: float) -> bool:
    return (
        abs(c2['open'] - c1['close']) <= tolerance
        and c2['high'] > c1['high']
        and c2['close'] >= c1_body_lo
        and c2['close'] <= c1_body_hi
        and c2['close'] > c1_mid
    )


def _check_c2_bearish(c1: pd.Series, c2: pd.Series,
                       c1_body_lo: float, c1_body_hi: float,
                       c1_mid: float, tolerance: float) -> bool:
    return (
        abs(c2['open'] - c1['close']) <= tolerance
        and c2['low'] < c1['low']
        and c2['close'] >= c1_body_lo
        and c2['close'] <= c1_body_hi
        and c2['close'] < c1_mid
    )


def _resolve_tp_cap(pair: str, timeframe: str) -> float:
    """
    Look up the TP cap for this instrument+timeframe combination.
    Returns 0.0 if not found (meaning no cap applied).
    """
    if not config.USE_TP_CAP:
        return 0.0
    key = f"{pair.upper()}_{timeframe.upper()}"
    return config.TP_CAP.get(key, config.TP_CAP_DEFAULT)


def _resolve_blocked_hours(pair: str, timeframe: str) -> list:
    """
    Look up the blocked UTC hours for this instrument+timeframe.
    Returns empty list if not found (meaning no hours blocked).
    """
    if not config.USE_SESSION_FILTER:
        return []
    key = f"{pair.upper()}_{timeframe.upper()}"
    return config.BLOCKED_HOURS.get(key, config.BLOCKED_HOURS_DEFAULT)


# ── Main Signal Generator ─────────────────────────────────────────────────────

def generate_signals(df: pd.DataFrame,
                     pair: str = "",
                     timeframe: str = "") -> tuple[list[Signal], dict]:
    """
    Scan the entire DataFrame and return all valid CRT signals
    plus a dictionary of filter rejection counts for the report.

    Parameters
    ----------
    df        : OHLCV DataFrame with 'datetime' column
    pair      : instrument name e.g. 'EURUSD' — used for filter lookup
    timeframe : timeframe label e.g. '1MIN' — used for filter lookup

    Returns
    -------
    signals   : list of Signal objects that passed all active filters
    stats     : dict with counts of how many C1s were rejected by each filter
    """
    signals:   list[Signal] = []
    n      = len(df)
    period = config.AVG_RANGE_PERIOD

    # Resolve filter values for this run
    tp_cap        = _resolve_tp_cap(pair, timeframe)
    blocked_hours = _resolve_blocked_hours(pair, timeframe)

    # Filter activity flags
    session_filter_on = config.USE_SESSION_FILTER and len(blocked_hours) > 0
    tp_cap_on         = config.USE_TP_CAP and tp_cap > 0.0

    # Rejection counters
    stats = {
        'total_c1_candidates':    0,
        'rejected_session_hour':  0,
        'rejected_tp_cap':        0,
        'signals_generated':      0,
    }

    used_c2: set[int] = set()

    for i in range(period, n - 1):
        c1 = df.iloc[i]

        # ── C1 Range Qualification ────────────────────────────────
        avg_rng = _avg_range(df, i, period)
        if np.isnan(avg_rng) or avg_rng == 0:
            continue

        c1_range = c1['high'] - c1['low']
        if c1_range < avg_rng:
            continue

        # ── C1 Direction ──────────────────────────────────────────
        if c1['close'] > c1['open']:
            direction = 'SELL'
        elif c1['close'] < c1['open']:
            direction = 'BUY'
        else:
            continue   # Doji — skip

        stats['total_c1_candidates'] += 1

        # ── FILTER 1: Session Hour Check ──────────────────────────
        # Check the UTC hour this C1 formed in.
        # If it is in the blocked list, discard immediately.
        c1_hour = int(c1['datetime'].hour)

        if session_filter_on and c1_hour in blocked_hours:
            stats['rejected_session_hour'] += 1
            continue   # C1 discarded — no C2 search

        # ── C1 Derived Levels ─────────────────────────────────────
        c1_body_hi = max(c1['open'], c1['close'])
        c1_body_lo = min(c1['open'], c1['close'])
        c1_mid     = (c1['high'] + c1['low']) / 2.0
        tolerance  = config.GAP_TOLERANCE_PCT * c1_range

        # ── C2 Search ─────────────────────────────────────────────
        tp_cap_rejections_this_c1 = 0

        for j in range(i + 1, n):
            if j in used_c2:
                c2_candidate = df.iloc[j]
                if _body_outside(c2_candidate, c1_body_lo, c1_body_hi):
                    break
                continue

            c2 = df.iloc[j]

            # Check C2 structural criteria
            if direction == 'SELL':
                is_c2 = _check_c2_bullish(c1, c2, c1_body_lo, c1_body_hi,
                                           c1_mid, tolerance)
            else:
                is_c2 = _check_c2_bearish(c1, c2, c1_body_lo, c1_body_hi,
                                           c1_mid, tolerance)

            if is_c2:
                entry   = c2['close']
                tp      = c1['open']
                tp_dist = abs(entry - tp)

                if tp_dist == 0:
                    break   # Entry == TP — no trade possible

                # ── FILTER 2: TP Distance Cap ─────────────────────
                # If TP distance exceeds the cap, reject this C2
                # but keep searching — another C2 further along may
                # have a smaller TP distance and pass the cap.
                if tp_cap_on and tp_dist > tp_cap:
                    stats['rejected_tp_cap'] += 1
                    tp_cap_rejections_this_c1 += 1
                    # Do not break — keep searching for a better C2
                    if _body_outside(c2, c1_body_lo, c1_body_hi):
                        break
                    continue

                # ── Build the signal ──────────────────────────────
                sl = (entry + tp_dist / 2.0
                      if direction == 'SELL'
                      else entry - tp_dist / 2.0)

                signals.append(Signal(
                    c1_idx=i,        c2_idx=j,
                    direction=direction,
                    entry=entry,     tp=tp,
                    sl=sl,           tp_dist=tp_dist,
                    c1_time=c1['datetime'],
                    c2_time=c2['datetime'],
                    c1_open=c1['open'],   c1_close=c1['close'],
                    c1_high=c1['high'],   c1_low=c1['low'],
                    c1_hour=c1_hour,
                    session_blocked=False,
                    tp_cap_applied=tp_cap_on,
                    tp_cap_value=tp_cap,
                ))
                used_c2.add(j)
                stats['signals_generated'] += 1
                break

            # If not a valid C2 — check if it invalidates the C1
            if _body_outside(c2, c1_body_lo, c1_body_hi):
                break   # C1 invalidated

            # Otherwise keep searching

    return signals, stats
