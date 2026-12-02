#!/usr/bin/env python3
"""纯中文模拟盘看板（只读代理 Freqtrade API 到 http://127.0.0.1:8081）。"""
from __future__ import annotations

import base64
import html
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = Path(os.environ.get("FREQTRADE_CONFIG", BASE_DIR / "config.json"))
HOST = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
PORT = int(os.environ.get("DASHBOARD_PORT", "8081"))


def load_api_auth() -> tuple[str, str]:
    if not CONFIG_PATH.exists():
        return "http://127.0.0.1:8080", ""
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    api = cfg.get("api_server", {})
    base = f"http://{api.get('listen_ip_address', '127.0.0.1')}:{api.get('listen_port', 8080)}"
    token = base64.b64encode(f"{api.get('username', '')}:{api.get('password', '')}".encode()).decode()
    return base, f"Basic {token}"


def fetch_json(base: str, auth: str, path: str, default):
    headers = {"Authorization": auth} if auth else {}
    req = urllib.request.Request(f"{base}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return default


def render_page() -> str:
    base, auth = load_api_auth()
    ping = fetch_json(base, auth, "/api/v1/ping", {})
    profit = fetch_json(base, auth, "/api/v1/profit", {})
    balance = fetch_json(base, auth, "/api/v1/balance", {})
    open_trades = fetch_json(base, auth, "/api/v1/status", [])
    closed = fetch_json(base, auth, "/api/v1/trades?limit=30", {})
    show_cfg = fetch_json(base, auth, "/api/v1/show_config", {})

    running = ping.get("status") == "pong"
    state_txt = "运行中（24小时自动盯盘）" if running else "未连接（请稍候刷新）"
    state_cls = "ok" if running else "err"
    strategy = html.escape(str(show_cfg.get("strategy", "WBLiveStrategy")))

    total_bal = float(balance.get("total", 10000.0) or 10000.0)
    profit_all = float(profit.get("profit_all_coin", 0.0) or 0.0)
    profit_pct = float(profit.get("profit_all_percent", 0.0) or 0.0)
    trade_cnt = int(profit.get("trade_count", 0) or 0)
    winrate = float(profit.get("winrate", 0.0) or 0.0) * 100
    p_cls = "pos" if profit_all > 0 else ("neg" if profit_all < 0 else "flat")

    open_rows = ""
    if isinstance(open_trades, list) and open_trades:
        for t in open_trades:
            pr = float(t.get("profit_pct", 0.0) or 0.0)
            pa = float(t.get("profit_abs", 0.0) or 0.0)
            c = "pos" if pa > 0 else ("neg" if pa < 0 else "flat")
            open_rows += (
                f"<tr><td>{html.escape(str(t.get('pair','')))}</td>"
                f"<td>{t.get('open_rate','-')}</td>"
                f"<td>{t.get('current_rate','-')}</td>"
                f"<td class='{c}'>{pa:+.2f} USDT ({pr:+.2f}%)</td>"
                f"<td>{html.escape(str(t.get('open_date',''))[:19])}</td></tr>"
            )
    else:
        open_rows = "<tr><td colspan='5' class='empty'>当前暂无持仓（正在等待买点信号）</td></tr>"

    closed_list = closed.get("trades", []) if isinstance(closed, dict) else []
    closed_rows = ""
    finished = [t for t in closed_list if not t.get("is_open", False)]
    if finished:
        for t in reversed(finished[-20:]):
            pr = float(t.get("profit_pct", 0.0) or 0.0)
            pa = float(t.get("profit_abs", 0.0) or 0.0)
            c = "pos" if pa > 0 else ("neg" if pa < 0 else "flat")
            closed_rows += (
                f"<tr><td>{html.escape(str(t.get('pair','')))}</td>"
                f"<td>{t.get('open_rate','-')}</td>"
                f"<td>{t.get('close_rate','-')}</td>"
                f"<td class='{c}'>{pa:+.2f} USDT ({pr:+.2f}%)</td>"
                f"<td>{html.escape(str(t.get('exit_reason','-')))}</td>"
                f"<td>{html.escape(str(t.get('close_date',''))[:19])}</td></tr>"
            )
    else:
        closed_rows = "<tr><td colspan='6' class='empty'>暂无已平仓交易记录</td></tr>"

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="15">
<title>Freqtrade Macro Trend 模拟盘中文看板</title>
<style>
  body {{ font-family: -apple-system, "PingFang SC", sans-serif; background:#0f172a; color:#e2e8f0; margin:0; padding:24px; }}
  .wrap {{ max-width:960px; margin:0 auto; }}
  .hdr {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:20px; }}
  .badge {{ padding:6px 12px; border-radius:999px; font-size:13px; font-weight:600; }}
  .ok {{ background:#064e3b; color:#6ee7b7; }}
  .err {{ background:#7f1d1d; color:#fca5a5; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin-bottom:22px; }}
  .card {{ background:#1e293b; border-radius:12px; padding:16px; border:1px solid #334155; }}
  .lbl {{ color:#94a3b8; font-size:13px; margin-bottom:6px; }}
  .val {{ font-size:24px; font-weight:700; }}
  .pos {{ color:#4ade80; }} .neg {{ color:#f87171; }} .flat {{ color:#cbd5e1; }}
  h2 {{ font-size:16px; margin:20px 0 10px; color:#cbd5e1; }}
  table {{ width:100%; border-collapse:collapse; background:#1e293b; border-radius:10px; overflow:hidden; font-size:14px; }}
  th, td {{ padding:10px 12px; text-align:left; border-bottom:1px solid #334155; }}
  th {{ background:#0f172a; color:#94a3b8; font-weight:600; }}
  .empty {{ text-align:center; color:#64748b; padding:18px; }}
  .tip {{ color:#94a3b8; font-size:12px; margin-top:16px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1 style="margin:0;font-size:22px;">Freqtrade Macro Trend 模拟盘（中文看板）</h1>
      <div style="color:#94a3b8;font-size:13px;margin-top:4px;">标的：比特币 BTC/USDT · 黄金 PAXG/USDT ｜ 策略：{strategy} ｜ 模式：纯模拟盘（无真实资金）</div>
    </div>
    <span class="badge {state_cls}">{state_txt}</span>
  </div>
  <div class="grid">
    <div class="card"><div class="lbl">模拟钱包总余额</div><div class="val">{total_bal:.2f} USDT</div></div>
    <div class="card"><div class="lbl">累计总盈亏</div><div class="val {p_cls}">{profit_all:+.2f} USDT ({profit_pct:+.2f}%)</div></div>
    <div class="card"><div class="lbl">累计开单数</div><div class="val">{trade_cnt} 笔</div></div>
    <div class="card"><div class="lbl">历史胜率</div><div class="val">{winrate:.1f}%</div></div>
  </div>
  <h2>当前持仓（正在进行的模拟单）</h2>
  <table><thead><tr><th>交易对</th><th>买入价</th><th>当前价</th><th>当前浮盈亏</th><th>开仓时间</th></tr></thead><tbody>{open_rows}</tbody></table>
  <h2>历史成交记录（已卖出）</h2>
  <table><thead><tr><th>交易对</th><th>买入价</th><th>卖出价</th><th>最终盈亏</th><th>卖出原因</th><th>平仓时间</th></tr></thead><tbody>{closed_rows}</tbody></table>
  <div class="tip">页面每 15 秒自动刷新一次，无需登录，仅本机可访问。</div>
</div>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = render_page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


if __name__ == "__main__":
    print(f"Dashboard running at http://{HOST}:{PORT}")
    HTTPServer((HOST, PORT), Handler).serve_forever()
