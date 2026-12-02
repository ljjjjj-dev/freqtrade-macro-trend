#!/usr/bin/env python3
"""纯中文量化模拟盘 K 线看板（只读代理 Freqtrade API 到 http://127.0.0.1:8081）。"""
from __future__ import annotations

import base64
import json
import os
import urllib.parse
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
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return default


def build_dashboard_payload(pair: str = "BTC/USDT") -> dict:
    base, auth = load_api_auth()
    ping = fetch_json(base, auth, "/api/v1/ping", {})
    profit = fetch_json(base, auth, "/api/v1/profit", {})
    balance = fetch_json(base, auth, "/api/v1/balance", {})
    open_trades = fetch_json(base, auth, "/api/v1/status", [])
    closed = fetch_json(base, auth, "/api/v1/trades?limit=50", {})
    show_cfg = fetch_json(base, auth, "/api/v1/show_config", {})

    q_pair = urllib.parse.quote(pair, safe="")
    candles = fetch_json(
        base,
        auth,
        f"/api/v1/pair_candles?pair={q_pair}&timeframe=4h&limit=240",
        {},
    )
    return {
        "running": ping.get("status") == "pong",
        "pair": pair,
        "strategy": show_cfg.get("strategy", "WBLiveStrategy"),
        "dry_run": show_cfg.get("dry_run", True),
        "balance": balance,
        "profit": profit,
        "open_trades": open_trades if isinstance(open_trades, list) else [],
        "closed_trades": closed.get("trades", []) if isinstance(closed, dict) else [],
        "candles": candles,
    }


HTML_PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Freqtrade Macro Trend · 中文 K 线看盘</title>
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<style>
  :root {
    --bg: #0b1120; --panel: #111827; --card: #1e293b; --border: #334155;
    --text: #f1f5f9; --muted: #94a3b8; --green: #22c55e; --red: #ef4444; --amber: #f59e0b;
  }
  * { box-sizing: border-box; }
  body { font-family: -apple-system, "PingFang SC", "SF Pro Text", sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 22px; }
  .wrap { max-width: 1180px; margin: 0 auto; }
  .hdr { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; margin-bottom: 18px; }
  .title { font-size: 22px; font-weight: 700; margin: 0; }
  .sub { color: var(--muted); font-size: 13px; margin-top: 4px; }
  .badges { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .badge { padding: 6px 12px; border-radius: 999px; font-size: 12px; font-weight: 600; }
  .ok { background: #064e3b; color: #6ee7b7; }
  .err { background: #7f1d1d; color: #fca5a5; }
  .sim { background: #1e293b; color: #fbbf24; border: 1px solid #475569; }
  .btn { background: var(--card); color: var(--text); border: 1px solid var(--border); border-radius: 8px; padding: 6px 12px; font-size: 13px; cursor: pointer; }
  .btn:hover { border-color: #64748b; }
  .btn.active { background: #2563eb; border-color: #3b82f6; color: #fff; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; margin-bottom: 18px; }
  .card { background: var(--card); border-radius: 12px; padding: 15px 16px; border: 1px solid var(--border); }
  .lbl { color: var(--muted); font-size: 12px; margin-bottom: 6px; }
  .val { font-size: 23px; font-weight: 700; }
  .pos { color: #4ade80; } .neg { color: #f87171; } .flat { color: #cbd5e1; }
  .chart-panel { background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 16px; margin-bottom: 18px; }
  .chart-top { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 12px; }
  .tabs { display: flex; gap: 8px; }
  .legend { display: flex; gap: 14px; font-size: 12px; color: var(--muted); flex-wrap: wrap; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; }
  #chart { width: 100%; height: 420px; }
  .checks { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; margin-top: 12px; }
  .chk { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 10px 12px; font-size: 13px; display: flex; justify-content: space-between; align-items: center; }
  .chk-pass { color: #4ade80; font-weight: 600; }
  .chk-fail { color: #94a3b8; }
  h2 { font-size: 15px; margin: 18px 0 10px; color: #cbd5e1; }
  table { width: 100%; border-collapse: collapse; background: var(--card); border-radius: 10px; overflow: hidden; font-size: 13px; }
  th, td { padding: 10px 12px; text-align: left; border-bottom: 1px solid var(--border); }
  th { background: var(--panel); color: var(--muted); font-weight: 600; }
  .empty { text-align: center; color: #64748b; padding: 18px; }
  .tip { color: var(--muted); font-size: 12px; margin-top: 14px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
</style>
</head>
<body>
<div class="wrap">
  <div class="hdr">
    <div>
      <h1 class="title">Freqtrade Macro Trend · 中文看盘</h1>
      <div class="sub" id="subline">标的：BTC/USDT（比特币） · PAXG/USDT（现货黄金） ｜ 周期：4 小时线 ｜ 模式：纯模拟盘</div>
    </div>
    <div class="badges">
      <span class="badge sim">纯模拟盘（无真实资金）</span>
      <span class="badge ok" id="stateBadge">连接中...</span>
      <button class="btn" onclick="refreshData()">立即刷新</button>
    </div>
  </div>

  <div class="grid">
    <div class="card"><div class="lbl">模拟钱包总余额</div><div class="val" id="totalBal">-- USDT</div></div>
    <div class="card"><div class="lbl">累计总盈亏</div><div class="val" id="profitAll">--</div></div>
    <div class="card"><div class="lbl">累计开单数</div><div class="val" id="tradeCnt">-- 笔</div></div>
    <div class="card"><div class="lbl">历史胜率</div><div class="val" id="winrate">--%</div></div>
  </div>

  <div class="chart-panel">
    <div class="chart-top">
      <div class="tabs">
        <button class="btn active" id="btnBTC" onclick="switchPair('BTC/USDT')">BTC/USDT（比特币）</button>
        <button class="btn" id="btnPAXG" onclick="switchPair('PAXG/USDT')">PAXG/USDT（现货黄金）</button>
      </div>
      <div class="legend">
        <span><i class="dot" style="background:#38bdf8"></i>EMA20（短线）</span>
        <span><i class="dot" style="background:#f59e0b"></i>EMA50（中线）</span>
        <span><i class="dot" style="background:#a855f7"></i>EMA200（牛熊线）</span>
        <span id="ohlcInfo">最新价：--</span>
      </div>
    </div>
    <div id="chart"></div>
    <div class="checks" id="signalChecks"></div>
  </div>

  <h2>当前持仓（正在进行的模拟单）</h2>
  <table><thead><tr><th>交易对</th><th>买入价</th><th>当前价</th><th>当前浮盈亏</th><th>开仓时间</th></tr></thead><tbody id="openBody"></tbody></table>

  <h2>历史成交记录（已平仓）</h2>
  <table><thead><tr><th>交易对</th><th>买入价</th><th>卖出价</th><th>最终盈亏</th><th>卖出原因</th><th>平仓时间</th></tr></thead><tbody id="closedBody"></tbody></table>

  <div class="tip">
    <span>提示：页面每 15 秒自动同步最新 4 小时 K 线与账户数据；只有当上方 4 项条件同时亮绿灯时，机器人会自动买入。</span>
    <span id="lastSync">上次同步：--</span>
  </div>
</div>

<script>
let currentPair = 'BTC/USDT';
let chart = null;
let candleSeries = null;
let ema20Series = null;
let ema50Series = null;
let ema200Series = null;

const EXIT_MAP = {
  'roi': '达到目标止盈',
  'trailing_stop_loss': '移动止盈保护',
  'stop_loss': '触发止损保护',
  'ema_cross_down': '均线死叉离场',
  'force_exit': '手动平仓',
  'exit_signal': '策略卖出信号'
};

function initChart() {
  const el = document.getElementById('chart');
  if (typeof LightweightCharts === 'undefined') {
    el.innerHTML = '<div style="padding:40px;text-align:center;color:#94a3b8;">K线图表库加载失败（请检查网络连接后刷新）</div>';
    return;
  }
  chart = LightweightCharts.createChart(el, {
    layout: { background: { color: '#111827' }, textColor: '#94a3b8' },
    grid: { vertLines: { color: '#1e293b' }, horzLines: { color: '#1e293b' } },
    timeScale: { timeVisible: true, secondsVisible: false, borderColor: '#334155' },
    rightPriceScale: { borderColor: '#334155' },
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal }
  });
  candleSeries = chart.addCandlestickSeries({
    upColor: '#22c55e', downColor: '#ef4444',
    borderUpColor: '#22c55e', borderDownColor: '#ef4444',
    wickUpColor: '#22c55e', wickDownColor: '#ef4444'
  });
  ema20Series = chart.addLineSeries({ color: '#38bdf8', lineWidth: 1.5, priceLineVisible: false });
  ema50Series = chart.addLineSeries({ color: '#f59e0b', lineWidth: 1.5, priceLineVisible: false });
  ema200Series = chart.addLineSeries({ color: '#a855f7', lineWidth: 2, priceLineVisible: false });
  window.addEventListener('resize', () => chart.applyOptions({ width: el.clientWidth }));
}

function switchPair(pair) {
  currentPair = pair;
  document.getElementById('btnBTC').classList.toggle('active', pair === 'BTC/USDT');
  document.getElementById('btnPAXG').classList.toggle('active', pair === 'PAXG/USDT');
  refreshData();
}

function fmtTime(iso) { return iso ? String(iso).replace('T', ' ').slice(0, 19) : '-'; }

async function refreshData() {
  try {
    const res = await fetch('/api/dashboard?pair=' + encodeURIComponent(currentPair));
    const d = await res.json();

    const sb = document.getElementById('stateBadge');
    sb.textContent = d.running ? '运行中（24小时自动盯盘）' : '未连接（请稍候刷新）';
    sb.className = 'badge ' + (d.running ? 'ok' : 'err');
    document.getElementById('subline').textContent =
      `标的：BTC/USDT（比特币） · PAXG/USDT（现货黄金） ｜ 策略：${d.strategy} ｜ 周期：4 小时线`;

    const bal = Number((d.balance && d.balance.total) || 10000);
    const pAll = Number((d.profit && d.profit.profit_all_coin) || 0);
    const pPct = Number((d.profit && d.profit.profit_all_percent) || 0);
    const cnt = Number((d.profit && d.profit.trade_count) || 0);
    const wr = Number((d.profit && d.profit.winrate) || 0) * 100;

    document.getElementById('totalBal').textContent = `${bal.toFixed(2)} USDT`;
    const pEl = document.getElementById('profitAll');
    pEl.textContent = `${pAll >= 0 ? '+' : ''}${pAll.toFixed(2)} USDT (${pPct >= 0 ? '+' : ''}${pPct.toFixed(2)}%)`;
    pEl.className = 'val ' + (pAll > 0 ? 'pos' : (pAll < 0 ? 'neg' : 'flat'));
    document.getElementById('tradeCnt').textContent = `${cnt} 笔`;
    document.getElementById('winrate').textContent = `${wr.toFixed(1)}%`;

    // Render K-line & indicators
    const cObj = d.candles || {};
    const cols = cObj.columns || [];
    const rows = cObj.data || [];
    const idx = name => cols.indexOf(name);
    const iTs = idx('__date_ts'), iO = idx('open'), iH = idx('high'), iL = idx('low'), iC = idx('close');
    const iE20 = idx('ema20'), iE50 = idx('ema50'), iE200 = idx('ema200'), iRsi = idx('rsi'), iAdx = idx('adx');
    const iBuy = idx('enter_long'), iSell = idx('exit_long');

    if (chart && rows.length && iTs >= 0) {
      const candles = [], e20 = [], e50 = [], e200 = [], markers = [];
      for (const r of rows) {
        const t = Math.floor(Number(r[iTs]) / 1000);
        candles.push({ time: t, open: r[iO], high: r[iH], low: r[iL], close: r[iC] });
        if (r[iE20] != null) e20.push({ time: t, value: r[iE20] });
        if (r[iE50] != null) e50.push({ time: t, value: r[iE50] });
        if (r[iE200] != null) e200.push({ time: t, value: r[iE200] });
        if (r[iBuy] === 1) markers.push({ time: t, position: 'belowBar', color: '#22c55e', shape: 'arrowUp', text: '买点' });
        if (r[iSell] === 1) markers.push({ time: t, position: 'aboveBar', color: '#f59e0b', shape: 'arrowDown', text: '卖点' });
      }
      candleSeries.setData(candles);
      ema20Series.setData(e20);
      ema50Series.setData(e50);
      ema200Series.setData(e200);
      candleSeries.setMarkers(markers.slice(-30));

      const last = rows[rows.length - 1];
      document.getElementById('ohlcInfo').textContent =
        `${currentPair} 最新价：${Number(last[iC]).toFixed(2)} USDT`;

      const v20 = Number(last[iE20] || 0), v50 = Number(last[iE50] || 0), v200 = Number(last[iE200] || 0);
      const vAdx = Number(last[iAdx] || 0), vRsi = Number(last[iRsi] || 0);
      const checks = [
        { name: '① 短线趋势（EMA20 > EMA50）', ok: v20 > v50, val: `${v20.toFixed(1)} / ${v50.toFixed(1)}` },
        { name: '② 大牛市结构（EMA50 > EMA200）', ok: v50 > v200, val: `${v50.toFixed(1)} / ${v200.toFixed(1)}` },
        { name: '③ 趋势够强（ADX > 20）', ok: vAdx > 20, val: `当前 ${vAdx.toFixed(1)}` },
        { name: '④ 动能健康（RSI 50–70）', ok: vRsi > 50 && vRsi < 70, val: `当前 ${vRsi.toFixed(1)}` }
      ];
      document.getElementById('signalChecks').innerHTML = checks.map(c =>
        `<div class="chk"><span>${c.name}</span><span class="${c.ok ? 'chk-pass' : 'chk-fail'}">${c.ok ? '满足' : '未满足'}（${c.val}）</span></div>`
      ).join('');
    }

    // Render open trades
    const openRows = (d.open_trades || []).map(t => {
      const pa = Number(t.profit_abs || 0), pr = Number(t.profit_pct || 0);
      const cls = pa > 0 ? 'pos' : (pa < 0 ? 'neg' : 'flat');
      return `<tr><td>${t.pair}</td><td>${t.open_rate}</td><td>${t.current_rate}</td><td class="${cls}">${pa >= 0 ? '+' : ''}${pa.toFixed(2)} USDT (${pr >= 0 ? '+' : ''}${pr.toFixed(2)}%)</td><td>${fmtTime(t.open_date)}</td></tr>`;
    }).join('');
    document.getElementById('openBody').innerHTML = openRows || "<tr><td colspan='5' class='empty'>当前暂无持仓（正在等待买点信号）</td></tr>";

    // Render closed trades
    const finished = (d.closed_trades || []).filter(t => !t.is_open).slice(-20).reverse();
    const closedRows = finished.map(t => {
      const pa = Number(t.profit_abs || 0), pr = Number(t.profit_pct || 0);
      const cls = pa > 0 ? 'pos' : (pa < 0 ? 'neg' : 'flat');
      const reason = EXIT_MAP[t.exit_reason] || t.exit_reason || '-';
      return `<tr><td>${t.pair}</td><td>${t.open_rate}</td><td>${t.close_rate}</td><td class="${cls}">${pa >= 0 ? '+' : ''}${pa.toFixed(2)} USDT (${pr >= 0 ? '+' : ''}${pr.toFixed(2)}%)</td><td>${reason}</td><td>${fmtTime(t.close_date)}</td></tr>`;
    }).join('');
    document.getElementById('closedBody').innerHTML = closedRows || "<tr><td colspan='6' class='empty'>暂无已平仓交易记录</td></tr>";

    document.getElementById('lastSync').textContent = '上次同步：' + new Date().toLocaleTimeString('zh-CN');
  } catch (e) {
    console.error(e);
  }
}

initChart();
refreshData();
setInterval(refreshData, 15000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/dashboard":
            qs = urllib.parse.parse_qs(parsed.query)
            pair = qs.get("pair", ["BTC/USDT"])[0]
            if pair not in ("BTC/USDT", "PAXG/USDT"):
                pair = "BTC/USDT"
            body = json.dumps(build_dashboard_payload(pair), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        body = HTML_PAGE.encode("utf-8")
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
