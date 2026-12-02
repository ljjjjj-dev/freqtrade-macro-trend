"""基础校验测试：确保配置模板脱敏合法、策略与风控模块语法完整。"""
from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_config_example_is_sanitized_and_dry_run() -> None:
    cfg = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    assert cfg["dry_run"] is True
    assert cfg["trading_mode"] == "spot"
    assert cfg["stake_amount"] == "unlimited"
    assert cfg["tradable_balance_ratio"] == 0.9
    assert cfg["max_open_trades"] == 2
    assert cfg["exchange"]["key"] == ""
    assert cfg["exchange"]["secret"] == ""
    assert "CHANGE_ME" in cfg["api_server"]["password"]
    assert "CHANGE_ME" in cfg["api_server"]["jwt_secret_key"]


def test_python_files_parse_cleanly() -> None:
    py_files = [
        ROOT / "user_data/strategies/agy_macro_4h_trend_v1.py",
        ROOT / "user_data/strategies/wb_risk_guard.py",
        ROOT / "user_data/strategies/wb_live_strategy.py",
        ROOT / "run/zh_dashboard.py",
        ROOT / "run/monthly_checkup.py",
    ]
    for path in py_files:
        source = path.read_text(encoding="utf-8")
        ast.parse(source, filename=str(path))
        assert "/Users/" not in source, f"Found hardcoded local user path in {path}"


def test_strategy_and_guard_definitions() -> None:
    trend_src = (ROOT / "user_data/strategies/agy_macro_4h_trend_v1.py").read_text(encoding="utf-8")
    assert "class AGY_Macro4hTrendV1" in trend_src
    assert 'timeframe = "4h"' in trend_src
    assert "can_short = False" in trend_src

    guard_src = (ROOT / "user_data/strategies/wb_risk_guard.py").read_text(encoding="utf-8")
    assert "class DailyLossGuardMixin" in guard_src
    assert "DAILY_LOSS_LIMIT" in guard_src
    assert "TOTAL_LOSS_LIMIT" in guard_src
