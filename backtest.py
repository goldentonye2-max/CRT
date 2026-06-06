# ═══════════════════════════════════════════════════════════════
#  CRT Backtesting Bot — backtest.py
#  Trade simulation engine — UNCHANGED from original
# ═══════════════════════════════════════════════════════════════

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

import pandas as pd

import config
from strategy import Signal


@dataclass
class Trade:
    signal:         Signal
    outcome:        str
    fill_idx:       Optional[int]
    close_idx:      Optional[int]
    fill_time:      Optional[pd.Timestamp]
    close_time:     Optional[pd.Timestamp]
    capital_before: float
    pnl_r:          float
    pnl_pct:        float
    capital_after:  float


def simulate(df: pd.DataFrame, signals: list[Signal]) -> list[Trade]:
    trades    = []
    capital   = config.INITIAL_CAPITAL
    risk_frac = config.RISK_PER_TRADE_PCT / 100.0
    max_exp   = config.MAX_CANDLES_EXPIRY
    n         = len(df)

    for sig in signals:
        cap_before = capital
        fill_idx = fill_time = None
        close_idx = close_time = None
        outcome  = None
        pnl_r    = 0.0
        pending_count = 0
        filled   = False

        for k in range(sig.c2_idx + 1, n):
            candle = df.iloc[k]
            hi     = candle['high']
            lo     = candle['low']
            ts     = candle['datetime']

            if not filled:
                pending_count += 1

                if sig.direction == 'SELL':
                    fill_triggered = hi >= sig.entry
                    tp_hit_early   = lo <= sig.tp
                else:
                    fill_triggered = lo <= sig.entry
                    tp_hit_early   = hi >= sig.tp

                if sig.direction == 'SELL':
                    same_bar_win = fill_triggered and lo <= sig.tp
                else:
                    same_bar_win = fill_triggered and hi >= sig.tp

                if same_bar_win:
                    outcome = 'WIN'; pnl_r = +2.0
                    fill_idx, fill_time   = k, ts
                    close_idx, close_time = k, ts
                    break

                if tp_hit_early and not fill_triggered:
                    outcome = 'CANCELLED_TP_HIT'
                    close_idx, close_time = k, ts
                    break

                if fill_triggered:
                    filled = True
                    fill_idx, fill_time = k, ts

                    if sig.direction == 'SELL':
                        tp_hit = lo <= sig.tp
                        sl_hit = hi >= sig.sl
                    else:
                        tp_hit = hi >= sig.tp
                        sl_hit = lo <= sig.sl

                    if sl_hit and tp_hit:
                        outcome = 'LOSS';  pnl_r = -1.0
                    elif tp_hit:
                        outcome = 'WIN';   pnl_r = +2.0
                    elif sl_hit:
                        outcome = 'LOSS';  pnl_r = -1.0

                    if outcome:
                        close_idx, close_time = k, ts
                        break
                    continue

                if pending_count >= max_exp:
                    outcome = 'CANCELLED_EXPIRED'
                    close_idx, close_time = k, ts
                    break

            else:
                if sig.direction == 'SELL':
                    tp_hit = lo <= sig.tp
                    sl_hit = hi >= sig.sl
                else:
                    tp_hit = hi >= sig.tp
                    sl_hit = lo <= sig.sl

                if sl_hit and tp_hit:
                    outcome = 'LOSS';  pnl_r = -1.0
                elif tp_hit:
                    outcome = 'WIN';   pnl_r = +2.0
                elif sl_hit:
                    outcome = 'LOSS';  pnl_r = -1.0

                if outcome:
                    close_idx, close_time = k, ts
                    break

        if outcome is None:
            outcome = 'CANCELLED_EXPIRED'

        pnl_pct = pnl_r * risk_frac * 100
        capital_after = cap_before * (1 + pnl_r * risk_frac)

        if outcome in ('WIN', 'LOSS'):
            capital = capital_after
        else:
            capital_after = cap_before
            pnl_pct = 0.0

        trades.append(Trade(
            signal=sig,
            outcome=outcome,
            fill_idx=fill_idx,
            close_idx=close_idx,
            fill_time=fill_time,
            close_time=close_time,
            capital_before=cap_before,
            pnl_r=pnl_r if outcome in ('WIN', 'LOSS') else 0.0,
            pnl_pct=pnl_pct,
            capital_after=capital_after,
        ))

    return trades
