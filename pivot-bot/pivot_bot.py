import os
from pathlib import Path

import yfinance as yf
import requests
import time
from datetime import datetime, time as dtime
import pandas as pd
import numpy as np


def _load_env():
    env_path = Path(__file__).resolve().parent / ".env.local"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if not key or key in os.environ:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ[key] = value


_load_env()

# ================= CONFIG =================

DISCORD_WEBHOOK = os.environ.get("DISCORD_WEBHOOK", "").strip()
if not DISCORD_WEBHOOK:
    raise SystemExit(
        "Missing DISCORD_WEBHOOK. Export it or create pivot-bot/.env.local with DISCORD_WEBHOOK=..."
    )

TICKERS = ["TSLA", "CRWD", "META", "NVDA", "AMD", "PLTR", "SNDK", "SPY", "QQQ", "AMZN", "MSFT"]

APPROACH_DISTANCE = 1.50   # dollars BEFORE level
CHECK_INTERVAL = 60        # seconds

# Only alert for main levels (reduce noise)
# Set to True to alert on ALL levels including R2, R3, S2, S3
ALERT_ALL_LEVELS = True

# =========================================

alerted = set()

def send_alert(msg):
    try:
        requests.post(DISCORD_WEBHOOK, json={"content": msg})
    except Exception as e:
        print(f"Discord webhook error: {e}")

def to_scalar(value):
    """Convert any pandas object to a Python scalar"""
    if isinstance(value, (pd.Series, pd.DataFrame)):
        value = value.iloc[0]
    if isinstance(value, (pd.Series, pd.DataFrame)):
        value = value.item()
    if isinstance(value, np.generic):
        value = value.item()
    return float(value)

def get_pivots(ticker):
    """Calculate classic pivot points from previous day's data"""
    try:
        df = yf.download(ticker, period="3d", interval="1d", progress=False)

        # Need at least 2 days
        if df.empty or len(df) < 2:
            return None

        prev = df.iloc[-2]

        # Robust scalar extraction
        H = to_scalar(prev["High"])
        L = to_scalar(prev["Low"])
        C = to_scalar(prev["Close"])

        PP = (H + L + C) / 3

        # Barchart standard pivot formulas - ONLY R and S levels
        pivots = {
            "R3": PP + 2*(H - L),
            "R2": PP + (H - L),
            "R1": 2*PP - L,
            "S1": 2*PP - H,
            "S2": PP - (H - L),
            "S3": PP - 2*(H - L),
        }
        
        return pivots
    except Exception as e:
        print(f"Error calculating pivots for {ticker}: {e}")
        return None

def calculate_vwap(df):
    """Calculate VWAP (Volume Weighted Average Price)"""
    try:
        # VWAP = Cumulative(Price * Volume) / Cumulative(Volume)
        typical_price = (df['High'] + df['Low'] + df['Close']) / 3
        tpv = typical_price * df['Volume']
        cumulative_tpv = tpv.cumsum()
        cumulative_volume = df['Volume'].cumsum()
        vwap = cumulative_tpv / cumulative_volume
        return to_scalar(vwap.iloc[-1])
    except Exception as e:
        return None

def get_price_with_indicators(ticker):
    """Get current price and VWAP"""
    try:
        # Get intraday data for current price and VWAP
        df_intraday = yf.download(ticker, period="1d", interval="1m", progress=False)
        
        if df_intraday.empty:
            return None, None
        
        # Robust scalar extraction for price
        price = to_scalar(df_intraday["Close"].iloc[-1])
        
        # Calculate VWAP from intraday data
        vwap = calculate_vwap(df_intraday)
        
        return price, vwap
        
    except Exception as e:
        print(f"Error getting price/indicators for {ticker}: {e}")
        return None, None

print("✅ Pivot bot started")
send_alert("✅ Pivot bot LIVE — R1/R2/R3 and S1/S2/S3 alerts enabled")

while True:
    now = datetime.now().time()

    # US market hours only (9:30 AM - 4:00 PM ET)
    if not (dtime(9, 30) <= now <= dtime(16, 0)):
        time.sleep(CHECK_INTERVAL)
        continue

    for ticker in TICKERS:
        try:
            price, vwap = get_price_with_indicators(ticker)
            pivots = get_pivots(ticker)

            if price is None or pivots is None:
                print(f"{ticker}: Unable to fetch data")
                continue

            # Filter levels if ALERT_ALL_LEVELS is False
            levels_to_check = pivots.items()
            if not ALERT_ALL_LEVELS:
                # Only check main levels: R1, S1
                levels_to_check = [(k, v) for k, v in pivots.items() 
                                  if k in ["R1", "S1"]]

            for level, value in levels_to_check:
                key = f"{ticker}_{level}"
                distance = abs(price - value)

                # Check if approaching (within APPROACH_DISTANCE)
                if distance <= APPROACH_DISTANCE:
                    if key not in alerted:
                        # Determine if it's resistance or support based on level name
                        is_resistance = level.startswith('R')
                        direction = "resistance" if is_resistance else "support"
                        arrow = "📈" if is_resistance else "📉"
                        
                        # Build alert message with VWAP only
                        vwap_text = f"VWAP: `${vwap:.2f}`" if vwap else "VWAP: N/A"
                        
                        msg = (
                            f"{arrow} **{ticker} approaching {level} ({direction})**\n"
                            f"Price: `${price:.2f}` → Level: `${value:.2f}` (${distance:.2f} away)\n"
                            f"{vwap_text}"
                        )
                        
                        send_alert(msg)
                        alerted.add(key)
                        print(f"✅ Alert sent: {ticker} {level} at ${value:.2f}")
                
                # Reset alert if price moves away significantly (allow re-alerting)
                elif distance > APPROACH_DISTANCE * 2:
                    if key in alerted:
                        alerted.discard(key)

        except Exception as e:
            print(f"❌ {ticker} error: {e}")

    time.sleep(CHECK_INTERVAL)