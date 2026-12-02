#!/usr/bin/env python3
"""模拟盘月度体检脚本（只读诊断，不自动修改正在运行的策略或配置）。

功能：
1. 读取本地模拟盘 API（默认 http://127.0.0.1:8080）统计当前总余额、总盈亏、胜率与交易笔数；
2. 拉取最近 90 天最新 4h 行情并运行一次回测对比；
3. 生成中文体检报告到 reports/YYYY-MM-DD-模拟盘月度体检报告.md（可通过 CHECKUP_OUT_DIR 覆盖）。
"""
from __future__ import annotations

import base64
import datetime as dt
import json
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(os.environ.get("FREQTRADE_CONFIG", BASE_DIR / "config.json"))
OUT_DIR = Path(os.environ.get("CHECKUP_OUT_DIR", BASE_DIR / "reports"))
FT = Path(os.environ.get("FREQTRADE_BIN", ""))
if not str(FT):
    venv_ft = BASE_DIR / ".venv/bin/freqtrade"
    FT = venv_ft if venv_ft.exists() else Path(shutil.which("freqtrade") or "freqtrade")


def fetch_api(base_url: str, path: str, auth: str, default):
    headers = {"Authorization": auth} if auth else {}
    req = urllib.request.Request(f"{base_url}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return default


def main() -> int:
    if not CONFIG_PATH.exists():
        print(f"未找到配置文件：{CONFIG_PATH}（请先从 config.example.json 复制为 config.json）")
        return 1

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    api = cfg.get("api_server", {})
    base_url = f"http://{api.get('listen_ip_address', '127.0.0.1')}:{api.get('listen_port', 8080)}"
    token = base64.b64encode(f"{api.get('username','')}:{api.get('password','')}".encode()).decode()
    auth = f"Basic {token}"

    ping = fetch_api(base_url, "/api/v1/ping", auth, {})
    balance = fetch_api(base_url, "/api/v1/balance", auth, {})
    profit = fetch_api(base_url, "/api/v1/profit", auth, {})

    today = dt.date.today().isoformat()
    start_90 = (dt.date.today() - dt.timedelta(days=90)).strftime("%Y%m%d")
    end_today = dt.date.today().strftime("%Y%m%d")

    env = os.environ.copy()

    # 1) 增量更新最近 90 天 4h 历史数据（只写 data 目录，不影响运行中的策略）
    subprocess.run(
        [
            str(FT), "download-data",
            "--config", str(CONFIG_PATH),
            "--userdir", str(BASE_DIR / "user_data"),
            "-p", "BTC/USDT", "PAXG/USDT",
            "-t", "4h", "--days", "120",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    # 2) 用最新 90 天行情回测当前策略（仅诊断）
    bt = subprocess.run(
        [
            str(FT), "backtesting",
            "--config", str(CONFIG_PATH),
            "--userdir", str(BASE_DIR / "user_data"),
            "-i", "4h",
            "--strategy", "WBLiveStrategy",
            "--timerange", f"{start_90}-{end_today}",
            "--cache", "none",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    summary_lines = [
        line for line in bt.stdout.splitlines()
        if any(k in line for k in ("WBLiveStrategy", "Tot Profit", "Drawdown", "Backtested"))
    ]
    summary_block = "\n".join(summary_lines[-6:]) if summary_lines else "（回测输出为空，请确保已安装 freqtrade 并下载历史数据）"

    total_bal = float(balance.get("total", 0.0) or 0.0)
    profit_all = float(profit.get("profit_all_coin", 0.0) or 0.0)
    profit_pct = float(profit.get("profit_all_percent", 0.0) or 0.0)
    trade_cnt = int(profit.get("trade_count", 0) or 0)
    winrate = float(profit.get("winrate", 0.0) or 0.0) * 100

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = OUT_DIR / f"{today}-模拟盘月度体检报告.md"
    report_path.write_text(
        f"""# 模拟盘月度体检报告（{today}）

> 状态：{'运行中' if ping.get('status') == 'pong' else '未连接'} ｜ 模式：纯模拟盘（`dry_run: true`）

## 一、实盘模拟账户表现
- **模拟钱包总余额**：`{total_bal:.2f} USDT`
- **累计总盈亏**：`{profit_all:+.2f} USDT`（`{profit_pct:+.2f}%`）
- **累计开单数**：`{trade_cnt} 笔`
- **历史胜率**：`{winrate:.1f}%`

## 二、近 90 天行情策略体检（{start_90} ～ {end_today}）
```text
{summary_block}
```

## 三、下一步建议
- 若近 90 天与实盘表现均稳健，**继续保持当前配置，无需修改**；
- 若出现连续明显亏损或长期零开单，可运行 `freqtrade hyperopt` 寻找新参数并经人工确认后再切换。
""",
        encoding="utf-8",
    )
    print(f"OK: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
