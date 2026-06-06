# ═══════════════════════════════════════════════════════════════
#  CRT Backtesting Bot — report.py
#  Statistics, equity curve, trade log
# ═══════════════════════════════════════════════════════════════

from __future__ import annotations
import pandas as pd
import config
from backtest import Trade


# ── Statistics ────────────────────────────────────────────────────────────────

def _equity_curve(trades: list[Trade]) -> list[float]:
    curve = [config.INITIAL_CAPITAL]
    for t in trades:
        curve.append(t.capital_after)
    return curve


def _max_drawdown_pct(equity: list[float]) -> float:
    peak   = equity[0]
    max_dd = 0.0
    for val in equity:
        if val > peak:
            peak = val
        dd = (peak - val) / peak * 100.0
        if dd > max_dd:
            max_dd = dd
    return max_dd


def _consecutive_streaks(trades: list[Trade]) -> tuple[int, int]:
    closed = [t for t in trades if t.outcome in ('WIN', 'LOSS')]
    max_w = max_l = cur_w = cur_l = 0
    for t in closed:
        if t.outcome == 'WIN':
            cur_w += 1; cur_l = 0
        else:
            cur_l += 1; cur_w = 0
        max_w = max(max_w, cur_w)
        max_l = max(max_l, cur_l)
    return max_w, max_l


# ── Report Builder ────────────────────────────────────────────────────────────

def build_report(trades: list[Trade],
                 pair: str = "",
                 timeframe: str = "",
                 filter_stats: dict | None = None) -> str:

    if not trades:
        return "  No trades were generated."

    total     = len(trades)
    wins      = sum(1 for t in trades if t.outcome == 'WIN')
    losses    = sum(1 for t in trades if t.outcome == 'LOSS')
    can_tp    = sum(1 for t in trades if t.outcome == 'CANCELLED_TP_HIT')
    can_exp   = sum(1 for t in trades if t.outcome == 'CANCELLED_EXPIRED')
    cancelled = can_tp + can_exp
    filled    = wins + losses
    win_rate  = (wins / filled * 100.0) if filled > 0 else 0.0

    gross_p   = sum(t.pnl_pct for t in trades if t.outcome == 'WIN')
    gross_l   = abs(sum(t.pnl_pct for t in trades if t.outcome == 'LOSS'))
    pf        = (gross_p / gross_l) if gross_l > 0 else float('inf')

    equity    = _equity_curve(trades)
    max_dd    = _max_drawdown_pct(equity)
    final_cap = trades[-1].capital_after
    max_w, max_l = _consecutive_streaks(trades)
    net_pnl   = (final_cap - config.INITIAL_CAPITAL) / config.INITIAL_CAPITAL * 100

    bar  = "=" * 54
    dash = "-" * 54

    subtitle_parts = [p for p in [pair.upper(), timeframe.upper()] if p]
    subtitle = ("   " + "  |  ".join(subtitle_parts)) if subtitle_parts else ""

    # Filter status lines
    sess_status = "ON" if config.USE_SESSION_FILTER else "OFF"
    tp_status   = "ON" if config.USE_TP_CAP         else "OFF"

    lines = [
        bar,
        "   CRT BACKTEST REPORT",
        *([ subtitle ] if subtitle else []),
        bar,
        f"   {'Initial Capital':<28}: {config.INITIAL_CAPITAL:>12,.2f}",
        f"   {'Final Capital':<28}: {final_cap:>12,.2f}",
        f"   {'Net P&L':<28}: {net_pnl:>+11.2f}%",
        f"   {'Max Drawdown':<28}: {max_dd:>11.2f}%",
        dash,
        f"   {'Total Signals':<28}: {total:>12,}",
        f"   {'Filled Trades':<28}: {filled:>12,}",
        f"   {'  Wins':<28}: {wins:>12,}",
        f"   {'  Losses':<28}: {losses:>12,}",
        f"   {'Cancelled (total)':<28}: {cancelled:>12,}",
        f"   {'  -> TP hit before fill':<28}: {can_tp:>12,}",
        f"   {'  -> Expired (no fill)':<28}: {can_exp:>12,}",
        f"   {'Win Rate':<28}: {win_rate:>11.1f}%",
        f"   {'Profit Factor':<28}: {pf:>12.2f}",
        f"   {'Max Consec. Wins':<28}: {max_w:>12}",
        f"   {'Max Consec. Losses':<28}: {max_l:>12}",
        dash,
        f"   {'Avg Range Period':<28}: {config.AVG_RANGE_PERIOD:>12}",
        f"   {'Gap Tolerance':<28}: {config.GAP_TOLERANCE_PCT*100:>10.1f}%",
        f"   {'Max Candles Expiry':<28}: {config.MAX_CANDLES_EXPIRY:>12}",
        f"   {'Risk Per Trade':<28}: {config.RISK_PER_TRADE_PCT:>11.1f}%",
        dash,
        f"   {'Session Hour Filter':<28}: {sess_status:>12}",
        f"   {'TP Cap Filter':<28}: {tp_status:>12}",
    ]

    # Filter rejection counts if provided
    if filter_stats:
        total_c1  = filter_stats.get('total_c1_candidates', 0)
        rej_sess  = filter_stats.get('rejected_session_hour', 0)
        rej_tp    = filter_stats.get('rejected_tp_cap', 0)
        lines += [
            f"   {'C1 Candidates':<28}: {total_c1:>12,}",
            f"   {'  Rejected (hour)':<28}: {rej_sess:>12,}",
            f"   {'  Rejected (TP cap)':<28}: {rej_tp:>12,}",
        ]

    lines.append(bar)
    return "\n".join(lines)


# ── Trade Log ─────────────────────────────────────────────────────────────────

def save_trade_log(trades: list[Trade], filepath: str) -> None:
    """Save full trade details to CSV — includes filter audit columns."""
    rows = []
    for idx, t in enumerate(trades, start=1):
        s = t.signal
        rows.append({
            '#':                idx,
            'direction':        s.direction,
            'c1_time':          s.c1_time,
            'c2_time':          s.c2_time,
            'c1_hour_utc':      s.c1_hour,
            'fill_time':        t.fill_time,
            'close_time':       t.close_time,
            'c1_open':          round(s.c1_open,  6),
            'c1_close':         round(s.c1_close, 6),
            'c1_high':          round(s.c1_high,  6),
            'c1_low':           round(s.c1_low,   6),
            'entry':            round(s.entry,    6),
            'tp':               round(s.tp,       6),
            'sl':               round(s.sl,       6),
            'tp_dist':          round(s.tp_dist,  6),
            'tp_cap_applied':   s.tp_cap_applied,
            'tp_cap_value':     round(s.tp_cap_value, 6),
            'outcome':          t.outcome,
            'pnl_r':            t.pnl_r,
            'pnl_pct':          round(t.pnl_pct, 4),
            'capital_before':   round(t.capital_before, 2),
            'capital_after':    round(t.capital_after,  2),
        })
    pd.DataFrame(rows).to_csv(filepath, index=False)
    print(f"  Trade log  ->  {filepath}  ({len(rows)} rows)")
