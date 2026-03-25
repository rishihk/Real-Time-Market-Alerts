# Real-Time Market Alerts

Small utilities for market monitoring. This repo currently includes **pivot-bot**, a long-running Python script that watches configured tickers and posts Discord alerts when price gets near classic daily pivot levels (R1–R3, S1–S3), with same-day VWAP in the message.

Data comes from [yfinance](https://github.com/ranaroussi/yfinance) (delayed / non‑professional grade; not a substitute for a real-time feed).

## Pivot bot: what it does

- Pulls the **previous session’s** high, low, and close to compute **pivot support/resistance** levels (Barchart-style R/S formulas; pivot point itself is not alerted).
- Polls **1-minute** intraday data for a **current price** and **session VWAP**.
- If price is within **`APPROACH_DISTANCE`** dollars of a level, it sends **one** Discord message per ticker/level until price moves away (see reset logic below).
- Loops only during **9:30–16:00** on the **clock of the machine running the script** (see [Timezone](#timezone)).

## Requirements

- Python 3.9+ recommended
- Packages: `yfinance`, `requests`, `pandas`, `numpy`

```bash
pip install yfinance requests pandas numpy
```

## Setup

### 1. Discord webhook

1. In Discord: **Server Settings → Integrations → Webhooks → New Webhook** (or use an existing one).
2. Copy the webhook URL. **Do not commit it.** Anyone with the URL can post to that channel.

### 2. Environment file

Create `pivot-bot/.env.local` with your webhook:

```bash
DISCORD_WEBHOOK=https://discord.com/api/webhooks/...
```

Alternatively, export the variable in your shell:

```bash
export DISCORD_WEBHOOK="https://discord.com/api/webhooks/..."
```

The script loads `pivot-bot/.env.local` automatically if present; values already set in the environment are not overwritten.

## Configuration

Edit `pivot-bot/pivot_bot.py` (top of file):

| Setting | Description |
|--------|-------------|
| `TICKERS` | List of symbols to monitor |
| `APPROACH_DISTANCE` | Alert when price is within this many **dollars** of a level |
| `CHECK_INTERVAL` | Seconds between full passes over all tickers |
| `ALERT_ALL_LEVELS` | `True`: R1–R3 and S1–S3. `False`: only R1 and S1 |

Alert **deduplication**: after an alert fires, the same ticker/level will not alert again until price is farther than **`APPROACH_DISTANCE * 2`** from that level, then it can fire again when price comes back inside the approach band.

## Run

From the repository root (or any directory; paths in the script are relative to the file):

```bash
python pivot-bot/pivot_bot.py
```

On startup it prints a status line and sends a single **“Pivot bot LIVE”** message to Discord.

Stop with `Ctrl+C`.

## Timezone

Market hours are implemented as `9:30`–`16:00` using **`datetime.now()` on the host** (local time), not a fixed US/Eastern clock. For US cash session alignment, run the bot on a machine whose local timezone is **US/Eastern**, or adjust the time window in code if you use another region.

## Security

- **Never** commit `pivot-bot/.env.local`. It is listed in `.gitignore`.
- If a webhook URL was ever exposed, regenerate it in Discord.

## Disclaimer

This tool is for informational and personal automation only. It is not financial advice. Market data may be delayed or inaccurate; verify signals on your own platform.
