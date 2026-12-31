from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import json
from tempfile import TemporaryDirectory
import unittest

from integrations import mt5_readonly as bridge

NOW = datetime(2026, 12, 31, 16, 0, tzinfo=timezone.utc)
LOGIN = 123456
SERVER = "Vantage-Test-Demo"


class FakeMT5:
    ACCOUNT_TRADE_MODE_DEMO = 0
    ACCOUNT_TRADE_MODE_REAL = 2
    TIMEFRAME_M5 = 5
    TIMEFRAME_M15 = 15
    TIMEFRAME_H1 = 16385

    def __init__(self):
        self.account = SimpleNamespace(trade_mode=0, login=LOGIN, server=SERVER,
                                       company="Vantage", trade_allowed=False,
                                       balance=999, name="PRIVATE_PERSON")
        self.terminal = SimpleNamespace(connected=True, trade_allowed=False, tradeapi_disabled=True)
        self.calls = []
        self.rows = [
            {"time": int(NOW.timestamp()) - 7200, "open": 100, "high": 105, "low": 99,
             "close": 104, "tick_volume": 10, "spread": 3, "real_volume": 1},
            {"time": int(NOW.timestamp()) - 3600, "open": 104, "high": 107, "low": 103,
             "close": 106, "tick_volume": 11, "spread": 4, "real_volume": 2}
        ]

    def initialize(self, path, timeout):
        self.calls.append(("initialize", path, timeout))
        return True

    def account_info(self):
        self.calls.append(("account_info",))
        return self.account

    def terminal_info(self):
        self.calls.append(("terminal_info",))
        return self.terminal

    def copy_rates_from_pos(self, symbol, timeframe, pos, count):
        self.calls.append(("copy_rates_from_pos", symbol, timeframe, pos, count))
        return self.rows

    def shutdown(self):
        self.calls.append(("shutdown",))


class ReadOnlyTests(unittest.TestCase):
    def take(self, api, **kwargs):
        config = dict(terminal_path="dedicated-terminal64.exe", expected_login=LOGIN,
                      expected_server=SERVER, symbols=["BTCUSD"], timeframes=["H1"], count=2, now=NOW)
        config.update(kwargs)
        return bridge.capture(api, **config)

    def test_closed_bars_only_and_no_private_details(self):
        api = FakeMT5()
        data = self.take(api)
        self.assertIn(("copy_rates_from_pos", "BTCUSD", api.TIMEFRAME_H1, 1, 2), api.calls)
        self.assertEqual(api.calls[-1], ("shutdown",))
        self.assertEqual(len(data["series"][0]["bars"]), 2)
        serialized = json.dumps(data)
        for private in (str(LOGIN), SERVER, "PRIVATE_PERSON", "balance", "999"):
            self.assertNotIn(private, serialized)
        self.assertEqual(data["mode"], "DEMO_VANTAGE_READ_ONLY")

    def test_real_and_contest_rejected_before_price_read(self):
        for mode in (1, 2):
            api = FakeMT5()
            api.account.trade_mode = mode
            with self.assertRaises(bridge.SafetyError): self.take(api)
            self.assertNotIn("copy_rates_from_pos", [c[0] for c in api.calls])
            self.assertEqual(api.calls[-1], ("shutdown",))

    def test_real_explicit_readonly_only(self):
        api = FakeMT5()
        api.account.trade_mode = api.ACCOUNT_TRADE_MODE_REAL
        api.account.server = "Vantage-Test-Live"
        data = self.take(api, account_mode="real", expected_server="Vantage-Test-Live")
        self.assertEqual(data["mode"], "REAL_VANTAGE_READ_ONLY")
        self.assertNotIn("Vantage-Test-Live", json.dumps(data))
        self.assertNotIn("PRIVATE_PERSON", json.dumps(data))
        self.assertNotIn("balance", json.dumps(data))
        self.assertLessEqual(set(c[0] for c in api.calls),
                             {"initialize", "account_info", "terminal_info", "copy_rates_from_pos", "shutdown"})

    def test_real_trading_permissions_still_block(self):
        for scope, field, value in (("account", "trade_allowed", True),
                                    ("terminal", "trade_allowed", True),
                                    ("terminal", "tradeapi_disabled", False),
                                    ("account", "trade_allowed", None)):
            api = FakeMT5()
            api.account.trade_mode = api.ACCOUNT_TRADE_MODE_REAL
            setattr(getattr(api, scope), field, value)
            with self.assertRaises(bridge.SafetyError): self.take(api, account_mode="real")
            self.assertNotIn("copy_rates_from_pos", [c[0] for c in api.calls])

    def test_explicit_real_rejects_demo_contest_and_unknown(self):
        for mode in (0, 1, 99):
            api = FakeMT5()
            api.account.trade_mode = mode
            with self.assertRaises(bridge.SafetyError): self.take(api, account_mode="real")
            self.assertNotIn("copy_rates_from_pos", [c[0] for c in api.calls])

    def test_other_demo_login_and_server_rejected(self):
        for field, value in (("login", 999), ("server", "Other-Demo"), ("company", "Other")):
            api = FakeMT5()
            setattr(api.account, field, value)
            if field == "company":
                api.account.server = "Other-Demo"
                with self.assertRaises(bridge.SafetyError): self.take(api, expected_server="Other-Demo")
            else:
                with self.assertRaises(bridge.SafetyError): self.take(api)
            self.assertNotIn("copy_rates_from_pos", [c[0] for c in api.calls])

    def test_any_trading_permission_or_missing_flag_blocks(self):
        for scope, field in (("account", "trade_allowed"), ("terminal", "trade_allowed"),
                             ("terminal", "tradeapi_disabled")):
            for value in (None, True if field == "trade_allowed" else False):
                api = FakeMT5()
                setattr(getattr(api, scope), field, value)
                with self.assertRaises(bridge.SafetyError): self.take(api)
                self.assertEqual(api.calls[-1], ("shutdown",))

    def test_switch_detected_after_read(self):
        api = FakeMT5()
        original = api.copy_rates_from_pos
        def switch(*args):
            data = original(*args)
            api.account.trade_mode = 2
            return data
        api.copy_rates_from_pos = switch
        with self.assertRaises(bridge.SafetyError): self.take(api)
        self.assertEqual(api.calls[-1], ("shutdown",))

    def test_reject_incomplete_future_duplicate_nonfinite(self):
        for case in ("missing", "future", "duplicate", "nan", "ohlc"):
            api = FakeMT5()
            if case == "missing": api.rows.pop()
            elif case == "future": api.rows[-1]["time"] = int(NOW.timestamp())
            elif case == "duplicate": api.rows[-1]["time"] = api.rows[0]["time"]
            elif case == "nan": api.rows[-1]["close"] = float("nan")
            else: api.rows[-1]["close"] = 1000
            with self.assertRaises(bridge.SafetyError): self.take(api)
            self.assertEqual(api.calls[-1], ("shutdown",))

    def test_invalid_symbol_timeframe_and_count_before_connect(self):
        for invalid in (dict(symbols=["EURUSD"]), dict(timeframes=["D1"]), dict(count=0), dict(account_mode="contest")):
            api = FakeMT5()
            with self.assertRaises(ValueError): self.take(api, **invalid)
            self.assertEqual(api.calls, [])

    def test_output_cannot_overwrite(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"snapshot.json"
            data = self.take(FakeMT5())
            bridge.save_snapshot(path, data)
            self.assertEqual(json.loads(path.read_text()), data)
            with self.assertRaises(FileExistsError): bridge.save_snapshot(path, data)


if __name__ == "__main__":
    unittest.main()
