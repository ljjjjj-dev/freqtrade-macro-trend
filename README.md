<p align="center">
  <img src="docs/icon.svg" width="120" alt="freqtrade-macro-trend logo">
</p>

<h1 align="center">freqtrade-macro-trend</h1>

<p align="center">
  <strong>中文</strong> | <a href="README.en.md">English</a>
</p>

<p align="center">
  基于 Freqtrade 的 BTC 与黄金（PAXG）4 小时宏观趋势现货量化机器人。<br>
  自带自动复利仓位、日亏/总亏硬风控保护、免登录中文看板与月度只读体检脚本。
</p>

<p align="center">
  <a href="https://github.com/ljjjjj-dev/freqtrade-macro-trend/actions/workflows/test.yml"><img src="https://github.com/ljjjjj-dev/freqtrade-macro-trend/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/Freqtrade-Spot%204H-10B981" alt="Freqtrade Spot 4H">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Mode-Dry%20Run%20Only-F59E0B" alt="Dry Run Only">
</p>

<p align="center">
  <a href="#核心特性">核心特性</a> •
  <a href="#回测表现">回测表现</a> •
  <a href="#快速开始">快速开始</a> •
  <a href="#中文看板与月度体检">中文看板与月度体检</a> •
  <a href="#目录结构">目录结构</a> •
  <a href="#免责声明">免责声明</a>
</p>

---

## 核心特性

1. **4 小时宏观趋势策略（`AGY_Macro4hTrendV1`）**
   - 仅做现货多头（`can_short = False`），交易 **BTC/USDT** 与 **PAXG/USDT（锚定现货黄金）**。
   - 使用 `EMA 20 / 50 / 200` 多头排列过滤大方向，搭配 `ADX > 20` 与 `RSI 50–70` 确认趋势强度，过滤高频震荡与手续费磨损。
   - 止损 `-7%`，配合追踪止盈（浮盈达到 `+6%` 后开启 `2.5%` 回撤保护）与均线死叉离场。
2. **自动复利滚雪球仓位**
   - 默认配置 `stake_amount: "unlimited"`、`tradable_balance_ratio: 0.90`、`max_open_trades: 2`：最多同时持有 2 笔，每笔自动使用当前可用余额的约 45%，盈利后自动滚大仓位。
3. **双层硬风控护栏（`DailyLossGuardMixin`）**
   - 通过 `WBLiveStrategy` 混入风控护栏：当**单日累计亏损 ≤ -500 USDT** 或 **历史累计净亏损 ≤ -1000 USDT** 时，自动拦截新买单并保护本金。
4. **中文只读看板 + 月度体检工具**
   - [run/zh_dashboard.py](run/zh_dashboard.py)：代理 Freqtrade 本地 API，提供免登录中文监控网页（默认 `http://127.0.0.1:8081`，每 15 秒自动刷新）。
   - [run/monthly_checkup.py](run/monthly_checkup.py)：只读诊断脚本，自动拉取近 90 天 4h 行情跑回测对比，并生成 Markdown 体检报告（绝不自动改动运行中的策略）。

---

## 回测表现

在 2022-11-28 ～ 2026-12-01（约 4 年完整牛熊周期，Binance 现货 4h 数据，含双边手续费）下的模拟回测对比：

| 模式 | 初始资金 | 仓位方式 | 成交笔数 | 4 年累计收益 | 最大回撤 | Sharpe / Calmar |
|---|---:|---|---:|---:|---:|---:|
| 固定单笔试跑 | 1,000 USDT | 固定 20 USDT/笔 | 166 笔 | `+16.62 USDT`（`+1.66%`） | `0.54%` | `0.70 / 3.47` |
| **自动复利滚雪球（默认）** | **10,000 USDT** | **`unlimited` / 90% 可用余额** | **142 笔** | **`+7,528.55 USDT`（`+75.29%`）** | **`11.03%`** | **`1.07 / 9.70`** |

> 注：历史回测仅代表过去数据表现，不代表未来收益。项目默认且强烈建议仅在 `dry_run: true`（纯模拟盘）模式下学习与观察。

---

## 快速开始

### 1. 准备环境

```bash
git clone https://github.com/ljjjjj-dev/freqtrade-macro-trend.git
cd freqtrade-macro-trend

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 创建本地配置（切勿上传到 Git）

```bash
cp config.example.json config.json
```

打开 `config.json`，把 `api_server` 中的 `jwt_secret_key`、`ws_token` 和 `password` 改成你自己的随机字符串。默认已开启 `"dry_run": true`（10,000 USDT 模拟钱包）。

### 3. 下载历史数据并运行回测

```bash
freqtrade download-data \
  --config config.json \
  --userdir user_data \
  -p BTC/USDT PAXG/USDT \
  -t 4h --days 365

freqtrade backtesting \
  --config config.json \
  --userdir user_data \
  -i 4h \
  --strategy WBLiveStrategy
```

### 4. 启动模拟盘（Dry Run）

```bash
freqtrade trade \
  --config config.json \
  --userdir user_data \
  --strategy WBLiveStrategy \
  --db-url sqlite:///tradesv3.dryrun.sqlite
```

---

## 中文看板与月度体检

- **启动中文看板**（默认监听 `http://127.0.0.1:8081`）：

```bash
python3 run/zh_dashboard.py
```

- **运行一次月度只读体检**（输出报告到 `reports/YYYY-MM-DD-模拟盘月度体检报告.md`）：

```bash
python3 run/monthly_checkup.py
```

两个脚本均支持通过环境变量自定义路径与端口：`FREQTRADE_CONFIG`、`DASHBOARD_HOST`、`DASHBOARD_PORT`、`CHECKUP_OUT_DIR`、`FREQTRADE_BIN`。

---

## 目录结构

```text
freqtrade-macro-trend/
├── .github/workflows/test.yml         # CI 自动校验
├── config.example.json                # 脱敏示例配置（默认 dry_run: true）
├── docs/icon.svg                      # 项目矢量 Logo
├── requirements.txt                   # Python 依赖
├── run/
│   ├── zh_dashboard.py                # 免登录中文只读看板
│   └── monthly_checkup.py             # 只读月度体检报告生成脚本
├── tests/
│   └── test_strategy_and_guard.py     # 配置脱敏与策略结构测试
└── user_data/strategies/
    ├── agy_macro_4h_trend_v1.py       # 4h 宏观趋势核心策略
    ├── wb_risk_guard.py               # 日亏 / 累计亏损自动停手护栏
    └── wb_live_strategy.py            # 策略与风控组合入口
```

---

## 免责声明

本项目仅供量化交易学习、策略研究与 **Freqtrade 模拟盘（`dry_run: true`）** 演练使用，**不构成任何投资或理财建议**。加密货币与商品资产波动剧烈，任何实盘操作均需自行承担全部风险。
