"""WorkBuddy 模拟盘风控 mixin：单日亏损 5% / 累计亏损 10% 后暂停新开仓。

只影响实盘/模拟盘（confirm_trade_entry 不参与回测），只读本地 SQLite，不连外网、不下真实单。
"""


import os
from pathlib import Path


class DailyLossGuardMixin:
    DB_PATH = os.environ.get(
        "FREQTRADE_DB_PATH",
        str(Path(__file__).resolve().parent.parent.parent / "tradesv3.dryrun.sqlite"),
    )
    DAILY_LOSS_LIMIT = -500.0   # 10000 USDT 的 5%
    TOTAL_LOSS_LIMIT = -1000.0  # 10000 USDT 的 10%

    def _wb_loss_blocked(self) -> bool:
        import sqlite3

        try:
            conn = sqlite3.connect(f"file:{self.DB_PATH}?mode=ro", uri=True, timeout=2)
            cur = conn.cursor()
            cur.execute(
                "SELECT COALESCE(SUM(close_profit_abs), 0) FROM trades "
                "WHERE is_open = 0 AND datetime(close_date, 'unixepoch', 'localtime') "
                ">= datetime('now', 'localtime', 'start of day')"
            )
            daily = float(cur.fetchone()[0] or 0)
            cur.execute(
                "SELECT COALESCE(SUM(close_profit_abs), 0) FROM trades WHERE is_open = 0"
            )
            total = float(cur.fetchone()[0] or 0)
            conn.close()
        except Exception:
            # 读不到数据库时不阻断交易，避免风控组件本身导致挂机中断
            return False
        return daily <= self.DAILY_LOSS_LIMIT or total <= self.TOTAL_LOSS_LIMIT

    def confirm_trade_entry(self, *args, **kwargs) -> bool:
        if not super().confirm_trade_entry(*args, **kwargs):
            return False
        return not self._wb_loss_blocked()
