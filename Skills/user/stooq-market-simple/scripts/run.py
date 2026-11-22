import urllib.request
import time

# ── helpers ──────────────────────────────────────────────────────────────────

def fetch_daily(symbol, retries=2):
    """Historical daily endpoint – best for indices & crypto (has full history)."""
    url = 'https://stooq.com/q/d/l/?s=' + symbol + '&i=d'
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as r:
                rows = r.read().decode('utf-8').strip().split('\n')
            if len(rows) < 3:
                return None
            last = rows[-1].split(',')
            prev = rows[-2].split(',')
            if last[4] in ('N/D', ''):
                return None
            close = float(last[4])
            chg = (close - float(prev[4])) / float(prev[4]) * 100
            return {'date': last[0], 'close': close, 'chg': chg}
        except Exception:
            if attempt < retries - 1:
                time.sleep(1)
    return None


def fetch_realtime(symbol, retries=2):
    """Real-time quote endpoint – more reliable for futures & forex."""
    url = 'https://stooq.com/q/l/?s=' + symbol + '&f=sd2t2ohlcv&h&e=csv'
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as r:
                rows = r.read().decode('utf-8').strip().split('\n')
            if len(rows) < 2:
                return None
            fields = rows[1].split(',')
            # fields: Symbol,Date,Time,Open,High,Low,Close,Volume
            if len(fields) < 7 or fields[6] in ('N/D', ''):
                return None
            close = float(fields[6])
            open_ = float(fields[3]) if fields[3] not in ('N/D', '') else None
            chg = (close - open_) / open_ * 100 if open_ else None
            return {'date': fields[1], 'close': close, 'chg': chg}
        except Exception:
            if attempt < retries - 1:
                time.sleep(1)
    return None


def get(symbol, mode='daily'):
    if mode == 'realtime':
        d = fetch_realtime(symbol)
        if d is None:
            d = fetch_daily(symbol)
        return d
    else:
        d = fetch_daily(symbol)
        if d is None:
            d = fetch_realtime(symbol)
        return d


# ── market list ──────────────────────────────────────────────────────────────
# Format: (Display Name, Stooq Symbol, fetch_mode)
# mode 'daily'    -> historical endpoint (indices, crypto)
# mode 'realtime' -> real-time endpoint  (futures, forex)

MARKETS = [
    # Indices
    ('S&P 500',       '^SPX',   'daily'),
    ('NASDAQ 100',    '^NDX',   'daily'),
    ('Dow Jones',     '^DJI',   'daily'),
    ('DAX',           '^DAX',   'daily'),
    ('FTSE 100',      '^UKX',   'daily'),
    ('Nikkei 225',    '^NKX',   'daily'),
    ('Hang Seng',     '^HSI',   'daily'),
    ('Shanghai Comp', '^SHC',   'daily'),
    # Crypto
    ('Bitcoin',       'BTC.V',  'daily'),
    ('Ethereum',      'ETH.V',  'daily'),
    # Commodities (futures - use realtime endpoint)
    ('Gold',          'GC.F',   'realtime'),
    ('Crude Oil',     'CL.F',   'realtime'),
    # Forex & USD Index
    ('USD Index',     'DX.F',   'realtime'),
    ('EUR/USD',       'EURUSD', 'realtime'),
    ('USD/JPY',       'USDJPY', 'realtime'),
    ('USD/CNY',       'USDCNY', 'realtime'),
]

# ── output ───────────────────────────────────────────────────────────────────

print('Global Market Snapshot')
print('-' * 48)
for name, sym, mode in MARKETS:
    d = get(sym, mode)
    if d:
        arrow = 'UP' if (d['chg'] or 0) >= 0 else 'DN'
        sign  = '+' if (d['chg'] or 0) >= 0 else ''
        price  = str(round(d['close'], 4) if d['close'] < 10 else round(d['close'], 2))
        if d['chg'] is not None:
            chgstr = sign + str(round(d['chg'], 2)) + '%'
        else:
            chgstr = 'n/a'
        date_tag = f"[{d['date']}]"
        print(f"{name:<18}{price:>12}  {arrow} {chgstr:<10} {date_tag}")
    else:
        print(f"{name:<18}{'N/A':>12}")
