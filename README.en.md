<p align="center">
  <img src="docs/icon.svg" width="120" alt="freqtrade-macro-trend logo">
</p>

<h1 align="center">freqtrade-macro-trend</h1>

<p align="center">
  <a href="README.md">中文</a> | <strong>English</strong>
</p>

<p align="center">
  A 4-hour spot macro-trend Freqtrade bot for BTC and tokenized gold (PAXG).<br>
  Includes compounding position sizing, daily/total loss circuit breakers, a read-only Chinese dashboard, and a monthly health-check script.
</p>

<p align="center">
  <a href="https://github.com/ljjjjj-dev/freqtrade-macro-trend/actions/workflows/test.yml"><img src="https://github.com/ljjjjj-dev/freqtrade-macro-trend/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Freqtrade-Spot%204H-10B981" alt="Freqtrade Spot 4H">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Mode-Dry%20Run%20Only-F59E0B" alt="Dry Run Only">
</p>

---

## Key Features

- **4H Macro Trend Strategy (`AGY_Macro4hTrendV1`)**: Spot-only (`can_short = False`) on `BTC/USDT` and `PAXG/USDT`, combining `EMA 20/50/200` alignment, `ADX > 20`, and `RSI 50–70` with a `-7%` stoploss and trailing profit protection (`+6%` offset / `2.5%` trail).
- **Compounding Position Sizing**: Uses `stake_amount: "unlimited"`, `tradable_balance_ratio: 0.90`, and `max_open_trades: 2` (~45% of available balance per trade).
- **Hard Loss Guard (`DailyLossGuardMixin`)**: Blocks new entries if daily realized loss hits `-500 USDT` or cumulative realized loss hits `-1000 USDT`.
- **Read-Only Tooling**:
  - `run/zh_dashboard.py`: Lightweight local Chinese web dashboard (`127.0.0.1:8081`).
  - `run/monthly_checkup.py`: Read-only 90-day diagnostic backtest & Markdown report generator.

## Quickstart

```bash
git clone https://github.com/ljjjjj-dev/freqtrade-macro-trend.git
cd freqtrade-macro-trend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp config.example.json config.json
# Edit jwt_secret_key, ws_token, and password in config.json (dry_run stays true)

freqtrade download-data --config config.json --userdir user_data -p BTC/USDT PAXG/USDT -t 4h --days 365
freqtrade backtesting --config config.json --userdir user_data -i 4h --strategy WBLiveStrategy
freqtrade trade --config config.json --userdir user_data --strategy WBLiveStrategy --db-url sqlite:///tradesv3.dryrun.sqlite
```

## Disclaimer

For educational, research, and **paper-trading (`dry_run: true`)** purposes only. Nothing in this repository constitutes financial or investment advice.
