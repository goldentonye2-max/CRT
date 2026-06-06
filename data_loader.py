# ═══════════════════════════════════════════════════════════════
#  CRT Backtesting Bot — data_loader.py
#  Unchanged from original
# ═══════════════════════════════════════════════════════════════

import pandas as pd

REQUIRED_COLUMNS = {'time', 'open', 'high', 'low', 'close'}


def load_csv(filepath: str) -> pd.DataFrame:
    df = pd.read_csv(filepath)
    df.columns = df.columns.str.lower().str.strip()

    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(
            f"CSV missing required columns: {missing}\n"
            f"Found: {list(df.columns)}"
        )

    for col in ['open', 'high', 'low', 'close']:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    df = df.dropna(subset=['open', 'high', 'low', 'close'])
    df['datetime'] = pd.to_datetime(df['time'], unit='s', utc=True)
    df = df.sort_values('datetime').reset_index(drop=True)

    invalid = df[df['high'] < df['low']]
    if len(invalid) > 0:
        print(f"  Warning: {len(invalid)} candles have High < Low")

    return df
