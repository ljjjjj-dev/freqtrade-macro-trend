"""WorkBuddy dry_run 模拟盘实际加载策略。

采用组合方式：风控 mixin 在前，透传 confirm_trade_entry；
2026-12-02 经用户确认升级为 4 年回测正收益冠军 AGY_Macro4hTrendV1（4h 大趋势，400 USDT/笔）。
本文件只用于模拟盘，不配置任何交易所 API Key/Secret。
"""

from agy_macro_4h_trend_v1 import AGY_Macro4hTrendV1
from wb_risk_guard import DailyLossGuardMixin


class WBLiveStrategy(DailyLossGuardMixin, AGY_Macro4hTrendV1):
    pass
