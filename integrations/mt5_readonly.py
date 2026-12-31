"""CDI-TRADER: read closed MT5 candles from a dedicated Vantage terminal in investor/read-only mode.

No broker orders, account balance, positions, history, credentials or signals are
exported. The official MetaTrader5 dependency is imported only by the Windows CLI.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
from typing import Any

TIMEFRAMES = {"M5": 300, "M15": 900, "H1": 3600}
SYMBOL_PATTERN = re.compile(r"(BTCUSD|ETHUSD|XAUUSD)(?:[._#-][A-Za-z0-9_-]{1,16})?\Z")
VERSION = "CDI-MT5-READONLY/2"
ACCOUNT_MODES = {"demo": "ACCOUNT_TRADE_MODE_DEMO", "real": "ACCOUNT_TRADE_MODE_REAL"}


class SafetyError(RuntimeError):
    """Fail closed without exposing account identifiers or terminal details."""


def guard(mt5: Any, expected_login: int, expected_server: str, account_mode: str) -> None:
    account = mt5.account_info()
    terminal = mt5.terminal_info()
    expected_mode = getattr(mt5, ACCOUNT_MODES[account_mode], None)
    if account is None or terminal is None or expected_mode is None:
        raise SafetyError("Impossible de vérifier le terminal ou le type de compte.")
    if not getattr(terminal, "connected", False):
        raise SafetyError("Terminal déconnecté.")
    if getattr(account, "trade_mode", None) != expected_mode:
        raise SafetyError("Le mode du compte ne correspond pas au mode explicitement sélectionné.")
    if getattr(account, "login", None) != expected_login or getattr(account, "server", None) != expected_server:
        raise SafetyError("Le compte ou serveur ne correspond pas à la configuration locale.")
    broker = f"{getattr(account, 'company', '')} {getattr(account, 'server', '')}".casefold()
    if "vantage" not in broker:
        raise SafetyError("Le courtier Vantage n'a pas pu être vérifié.")
    if getattr(account, "trade_allowed", None) is not False:
        raise SafetyError("Le compte doit être connecté en lecture seule (mot de passe investisseur).")
    if getattr(terminal, "trade_allowed", None) is not False:
        raise SafetyError("Désactiver le trading algorithmique dans MT5.")
    if getattr(terminal, "tradeapi_disabled", None) is not True:
        raise SafetyError("Bloquer également le trading via l'API Python externe dans MT5.")


def validate_request(symbols: list[str], timeframes: list[str], count: int) -> None:
    if type(count) is not int or not 1 <= count <= 5000:
        raise ValueError("Nombre de bougies hors limites (1 à 5000).")
    if not symbols or len(symbols) != len(set(symbols)) or any(not SYMBOL_PATTERN.fullmatch(s) for s in symbols):
        raise ValueError("Utiliser les symboles autorisés BTCUSD, ETHUSD, XAUUSD et leurs suffixes vérifiés.")
    if not timeframes or len(timeframes) != len(set(timeframes)) or any(t not in TIMEFRAMES for t in timeframes):
        raise ValueError("Unités autorisées : M5, M15, H1.")


def normalize_bars(raw: Any, count: int, seconds: int, now: datetime) -> list[dict]:
    if raw is None or len(raw) != count:
        raise SafetyError("Historique absent ou incomplet.")
    bars = []
    previous_time = -1
    for row in raw:
        try:
            t = int(row["time"])
            prices = {k: float(row[k]) for k in ("open", "high", "low", "close")}
            tick_volume, spread, real_volume = (int(row[k]) for k in ("tick_volume", "spread", "real_volume"))
        except (KeyError, ValueError, TypeError, OverflowError, IndexError) as exc:
            raise SafetyError("Données de marché non conformes.") from exc
        if t <= 0 or t <= previous_time or t + seconds > now.timestamp():
            raise SafetyError("Horodatage non chronologique ou bougie non clôturée.")
        if not all(math.isfinite(v) and v > 0 for v in prices.values()):
            raise SafetyError("Prix non valides.")
        if prices["low"] > min(prices["open"], prices["close"]) or prices["high"] < max(prices["open"], prices["close"]):
            raise SafetyError("Incohérence OHLC.")
        if min(tick_volume, spread, real_volume) < 0:
            raise SafetyError("Volume ou spread invalide.")
        bars.append({"open_time_utc": datetime.fromtimestamp(t, timezone.utc).isoformat(),
                     **prices, "tick_volume": tick_volume, "spread_points": spread,
                     "real_volume": real_volume})
        previous_time = t
    return bars


def capture(mt5: Any, *, terminal_path: str, expected_login: int, expected_server: str,
            symbols: list[str], timeframes: list[str], count: int,
            now: datetime | None = None, account_mode: str = "demo") -> dict:
    validate_request(symbols, timeframes, count)
    if account_mode not in ACCOUNT_MODES:
        raise ValueError("Mode de compte non autorisé.")
    if type(expected_login) is not int or expected_login <= 0 or not expected_server.strip():
        raise ValueError("Configuration locale du compte manquante.")
    if now is not None and (now.tzinfo is None or now.utcoffset() is None):
        raise ValueError("L'horloge de référence doit être UTC/avec fuseau.")
    # No login/password passed to Python; terminal must already be signed in manually.
    if not mt5.initialize(terminal_path, timeout=10000):
        raise SafetyError("Impossible d'ouvrir la connexion locale au terminal.")
    try:
        guard(mt5, expected_login, expected_server, account_mode)
        capture_time = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        series = []
        for symbol in symbols:
            for timeframe in timeframes:
                guard(mt5, expected_login, expected_server, account_mode)
                # Index 0 is the forming bar; start at 1. No symbol_select mutation.
                constant = getattr(mt5, f"TIMEFRAME_{timeframe}", None)
                if constant is None:
                    raise SafetyError("Unité de temps non disponible.")
                raw = mt5.copy_rates_from_pos(symbol, constant, 1, count)
                guard(mt5, expected_login, expected_server, account_mode)
                bars = normalize_bars(raw, count, TIMEFRAMES[timeframe], capture_time)
                last_close = datetime.fromisoformat(bars[-1]["open_time_utc"]).timestamp() + TIMEFRAMES[timeframe]
                series.append({"symbol": symbol, "timeframe": timeframe,
                               "age_latest_closed_bar_seconds": int(capture_time.timestamp() - last_close),
                               "bars": bars})
        guard(mt5, expected_login, expected_server, account_mode)
        return {"schema": VERSION, "mode": f"{account_mode.upper()}_VANTAGE_READ_ONLY",
                "purpose": "historical_closed_bars_only_not_trading_signals",
                "captured_at_utc": capture_time.isoformat(), "series": series}
    finally:
        mt5.shutdown()


def save_snapshot(path: Path, snapshot: dict) -> None:
    # Never overwrite: each capture is a standalone observation.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        json.dump(snapshot, file, ensure_ascii=False, indent=2, allow_nan=False)
        file.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terminal", required=True, help="Local path to dedicated MT5 terminal64.exe")
    parser.add_argument("--account-mode", choices=tuple(ACCOUNT_MODES), default="demo",
                        help="Real requires explicit selection and read-only investor login; default demo.")
    parser.add_argument("--symbol", action="append", required=True)
    parser.add_argument("--timeframe", action="append")
    parser.add_argument("--count", type=int, default=200)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "win32":
        print("Le connecteur officiel exige Windows ; aucun accès MT5 effectué.", file=sys.stderr)
        return 2
    try:
        if not Path(args.terminal).is_file():
            raise SafetyError("Terminal MT5 dédié introuvable.")
        if args.output.exists():
            raise SafetyError("Le fichier de sortie existe déjà.")
        login = int(os.environ.get("CDI_MT5_EXPECTED_LOGIN", ""))
        server = os.environ.get("CDI_MT5_EXPECTED_SERVER", "")
        validate_request(args.symbol, args.timeframe or ["M5", "H1"], args.count)
        if login <= 0 or not server.strip():
            raise ValueError("Configuration locale du compte manquante.")
        import MetaTrader5 as mt5
        snapshot = capture(mt5, terminal_path=args.terminal, expected_login=login,
                           expected_server=server, symbols=args.symbol,
                           timeframes=args.timeframe or ["M5", "H1"], count=args.count, account_mode=args.account_mode)
        save_snapshot(args.output, snapshot)
    except SafetyError as exc:
        print(f"ARRÊT SÉCURITÉ : {exc}", file=sys.stderr)
        return 2
    except (ValueError, ImportError, OSError):
        print("ARRÊT : vérifier la configuration locale, la dépendance MT5 et le chemin de sortie.", file=sys.stderr)
        return 2
    print("Capture de bougies clôturées effectuée, aucune transaction.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
