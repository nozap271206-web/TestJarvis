import json
import math
import threading
import time
from datetime import datetime
from pathlib import Path
from rich.table import Table
from rich.panel import Panel
from core.display import console

_broker = None
_broker_type = None
_lock = threading.Lock()
_auto_jobs: dict = {}

_PAPER_FILE = Path(__file__).parent.parent / "data" / "paper_trades.json"


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _safe(v):
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def _connected() -> bool:
    if _broker is None:
        console.print("[red]Aucun broker connecté. Tapez: connect [mt5|alpaca|paper]")
        return False
    return True


# ─── Paper Broker ─────────────────────────────────────────────────────────────

class PaperBroker:
    name = "Paper Trading"

    def _load(self) -> dict:
        if not _PAPER_FILE.exists():
            return {"balance": 10000.0, "positions": {}, "history": [], "next_ticket": 1000}
        return json.loads(_PAPER_FILE.read_text(encoding="utf-8"))

    def _save(self, data: dict):
        _PAPER_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def _price(self, symbol: str) -> float:
        import yfinance as yf
        try:
            return float(yf.Ticker(symbol).fast_info.last_price)
        except Exception:
            raise ValueError(f"Impossible d'obtenir le prix pour {symbol}")

    def disconnect(self):
        pass

    def account_info(self) -> dict:
        data = self._load()
        equity = data["balance"]
        for pos in data["positions"].values():
            try:
                current = self._price(pos["symbol"])
                mult = 1 if pos["type"] == "BUY" else -1
                equity += mult * (current - pos["price_open"]) * pos["volume"]
            except Exception:
                pass
        return {
            "login": "PAPER", "name": "Paper Account", "server": "Simulation",
            "balance": data["balance"], "equity": equity,
            "margin": 0, "free_margin": equity, "margin_level": 0,
            "profit": equity - data["balance"], "currency": "USD", "leverage": "1:1",
        }

    def get_positions(self) -> list:
        data = self._load()
        result = []
        for ticket, pos in data["positions"].items():
            try:
                current = self._price(pos["symbol"])
            except Exception:
                current = pos["price_open"]
            mult = 1 if pos["type"] == "BUY" else -1
            profit = mult * (current - pos["price_open"]) * pos["volume"]
            result.append({
                "ticket": int(ticket), "symbol": pos["symbol"], "type": pos["type"],
                "volume": pos["volume"], "price_open": pos["price_open"],
                "price_current": current, "sl": pos.get("sl", 0), "tp": pos.get("tp", 0),
                "profit": profit, "time": pos.get("time", ""), "comment": pos.get("comment", ""),
            })
        return result

    def get_orders(self) -> list:
        return []

    def place_order(self, symbol: str, side: str, volume: float,
                    entry=None, sl=None, tp=None, comment="Jarvis") -> dict:
        data = self._load()
        price = entry if entry else self._price(symbol)
        ticket = data["next_ticket"]
        data["next_ticket"] += 1
        data["positions"][str(ticket)] = {
            "symbol": symbol, "type": side.upper(),
            "volume": volume, "price_open": price,
            "sl": sl or 0, "tp": tp or 0,
            "time": _now(), "comment": comment,
        }
        self._save(data)
        return {"ticket": ticket, "price": price, "volume": volume}

    def close_position(self, ticket) -> bool:
        data = self._load()
        key = str(ticket)
        if key not in data["positions"]:
            raise ValueError(f"Position {ticket} introuvable")
        pos = data["positions"].pop(key)
        try:
            close_price = self._price(pos["symbol"])
        except Exception:
            close_price = pos["price_open"]
        mult = 1 if pos["type"] == "BUY" else -1
        profit = mult * (close_price - pos["price_open"]) * pos["volume"]
        data["balance"] += profit
        data["history"].append({**pos, "ticket": ticket, "price_close": close_price,
                                 "profit": profit, "closed": _now()})
        self._save(data)
        return True

    def close_all(self):
        data = self._load()
        for ticket in list(data["positions"].keys()):
            self.close_position(int(ticket))

    def close_symbol(self, symbol: str):
        data = self._load()
        tickets = [int(k) for k, v in data["positions"].items() if v["symbol"] == symbol.upper()]
        for t in tickets:
            self.close_position(t)

    def modify_position(self, ticket, sl=None, tp=None) -> bool:
        data = self._load()
        key = str(ticket)
        if key not in data["positions"]:
            raise ValueError(f"Position {ticket} introuvable")
        if sl is not None:
            data["positions"][key]["sl"] = sl
        if tp is not None:
            data["positions"][key]["tp"] = tp
        self._save(data)
        return True

    def get_price(self, symbol: str) -> tuple:
        p = self._price(symbol)
        return p, p

    def get_history(self, n: int = 20) -> list:
        return self._load().get("history", [])[-n:]


# ─── MetaTrader 5 Broker ──────────────────────────────────────────────────────

class MT5Broker:
    name = "MetaTrader 5"

    def __init__(self):
        try:
            import MetaTrader5 as mt5
            self._mt5 = mt5
        except ImportError:
            raise RuntimeError("MetaTrader5 non installé.\nTapez: pip install MetaTrader5")

    def disconnect(self):
        self._mt5.shutdown()

    def account_info(self) -> dict:
        info = self._mt5.account_info()
        if not info:
            raise RuntimeError(f"Erreur compte: {self._mt5.last_error()}")
        return {
            "login": info.login, "name": info.name, "server": info.server,
            "balance": info.balance, "equity": info.equity,
            "margin": info.margin, "free_margin": info.margin_free,
            "margin_level": info.margin_level, "profit": info.profit,
            "currency": info.currency, "leverage": f"1:{info.leverage}",
        }

    def get_positions(self) -> list:
        positions = self._mt5.positions_get() or []
        return [{
            "ticket": p.ticket, "symbol": p.symbol,
            "type": "BUY" if p.type == 0 else "SELL",
            "volume": p.volume, "price_open": p.price_open,
            "price_current": p.price_current,
            "sl": p.sl, "tp": p.tp, "profit": p.profit,
            "time": datetime.fromtimestamp(p.time).strftime("%Y-%m-%d %H:%M"),
            "comment": p.comment,
        } for p in positions]

    def get_orders(self) -> list:
        orders = self._mt5.orders_get() or []
        type_map = {0: "BUY", 1: "SELL", 2: "BUY LIMIT", 3: "SELL LIMIT", 4: "BUY STOP", 5: "SELL STOP"}
        return [{
            "ticket": o.ticket, "symbol": o.symbol,
            "type": type_map.get(o.type, str(o.type)),
            "volume": o.volume_initial, "price": o.price_open,
            "sl": o.sl, "tp": o.tp,
            "time": datetime.fromtimestamp(o.time_setup).strftime("%Y-%m-%d %H:%M"),
        } for o in orders]

    def place_order(self, symbol: str, side: str, volume: float,
                    entry=None, sl=None, tp=None, comment="Jarvis") -> dict:
        mt5 = self._mt5
        sym_info = mt5.symbol_info(symbol)
        if not sym_info:
            raise RuntimeError(f"Symbole {symbol} introuvable")
        if not sym_info.visible:
            mt5.symbol_select(symbol, True)

        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            raise RuntimeError(f"Pas de tick pour {symbol}")

        is_buy = side.lower() == "buy"

        if entry is None:
            price = tick.ask if is_buy else tick.bid
            action = mt5.TRADE_ACTION_DEAL
            otype = mt5.ORDER_TYPE_BUY if is_buy else mt5.ORDER_TYPE_SELL
        else:
            price = float(entry)
            action = mt5.TRADE_ACTION_PENDING
            cur = tick.ask if is_buy else tick.bid
            if is_buy:
                otype = mt5.ORDER_TYPE_BUY_LIMIT if price < cur else mt5.ORDER_TYPE_BUY_STOP
            else:
                otype = mt5.ORDER_TYPE_SELL_LIMIT if price > cur else mt5.ORDER_TYPE_SELL_STOP

        req = {
            "action": action, "symbol": symbol,
            "volume": float(volume), "type": otype, "price": price,
            "deviation": 20, "magic": 234000, "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        if sl:
            req["sl"] = float(sl)
        if tp:
            req["tp"] = float(tp)

        result = mt5.order_send(req)
        if not result or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = result.retcode if result else "N/A"
            raise RuntimeError(f"Ordre échoué (code {code}): {mt5.last_error()}")
        return {"ticket": result.order, "price": result.price, "volume": volume}

    def close_position(self, ticket) -> bool:
        mt5 = self._mt5
        pos_list = mt5.positions_get(ticket=int(ticket))
        if not pos_list:
            raise RuntimeError(f"Position {ticket} introuvable")
        pos = pos_list[0]
        tick = mt5.symbol_info_tick(pos.symbol)
        is_buy = pos.type == mt5.POSITION_TYPE_BUY
        req = {
            "action": mt5.TRADE_ACTION_DEAL, "symbol": pos.symbol,
            "volume": pos.volume,
            "type": mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
            "position": int(ticket), "price": tick.bid if is_buy else tick.ask,
            "deviation": 20, "magic": 234000, "comment": "Jarvis close",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(req)
        return result and result.retcode == mt5.TRADE_RETCODE_DONE

    def close_all(self):
        for pos in self.get_positions():
            self.close_position(pos["ticket"])

    def close_symbol(self, symbol: str):
        for pos in self.get_positions():
            if pos["symbol"] == symbol.upper():
                self.close_position(pos["ticket"])

    def modify_position(self, ticket, sl=None, tp=None) -> bool:
        mt5 = self._mt5
        pos_list = mt5.positions_get(ticket=int(ticket))
        if not pos_list:
            raise RuntimeError(f"Position {ticket} introuvable")
        pos = pos_list[0]
        req = {
            "action": mt5.TRADE_ACTION_SLTP, "symbol": pos.symbol,
            "position": int(ticket),
            "sl": float(sl) if sl is not None else pos.sl,
            "tp": float(tp) if tp is not None else pos.tp,
        }
        result = mt5.order_send(req)
        return result and result.retcode == mt5.TRADE_RETCODE_DONE

    def get_price(self, symbol: str) -> tuple:
        tick = self._mt5.symbol_info_tick(symbol)
        if not tick:
            raise RuntimeError(f"Pas de tick pour {symbol}")
        return tick.bid, tick.ask

    def get_history(self, n: int = 20) -> list:
        from datetime import timedelta
        mt5 = self._mt5
        deals = mt5.history_deals_get(datetime.now() - timedelta(days=90), datetime.now())
        if not deals:
            return []
        result = []
        for d in list(deals)[-n:]:
            result.append({
                "ticket": d.ticket, "symbol": d.symbol,
                "type": "BUY" if d.type == 0 else "SELL",
                "volume": d.volume, "price_close": d.price,
                "profit": d.profit,
                "closed": datetime.fromtimestamp(d.time).strftime("%Y-%m-%d %H:%M"),
            })
        return result


# ─── Alpaca Broker ────────────────────────────────────────────────────────────

class AlpacaBroker:
    name = "Alpaca"

    def __init__(self):
        try:
            from alpaca.trading.client import TradingClient
            self._TC = TradingClient
        except ImportError:
            raise RuntimeError("alpaca-py non installé.\nTapez: pip install alpaca-py")

    def disconnect(self):
        self._client = None

    def account_info(self) -> dict:
        acc = self._client.get_account()
        return {
            "login": acc.account_number, "name": "Alpaca",
            "server": "paper" if getattr(acc, 'paper', True) else "live",
            "balance": float(acc.cash), "equity": float(acc.portfolio_value),
            "margin": float(acc.initial_margin or 0),
            "free_margin": float(acc.buying_power),
            "margin_level": 0,
            "profit": float(acc.unrealized_pl or 0),
            "currency": "USD", "leverage": "1:4",
        }

    def get_positions(self) -> list:
        return [{
            "ticket": p.asset_id, "symbol": p.symbol,
            "type": "BUY" if float(p.qty) > 0 else "SELL",
            "volume": abs(float(p.qty)),
            "price_open": float(p.avg_entry_price),
            "price_current": float(p.current_price or 0),
            "sl": 0, "tp": 0,
            "profit": float(p.unrealized_pl or 0),
            "time": "", "comment": "",
        } for p in self._client.get_all_positions()]

    def get_orders(self) -> list:
        from alpaca.trading.requests import GetOrdersRequest
        from alpaca.trading.enums import QueryOrderStatus
        orders = self._client.get_orders(GetOrdersRequest(status=QueryOrderStatus.OPEN))
        return [{
            "ticket": str(o.id), "symbol": o.symbol,
            "type": f"{o.side.value.upper()} {o.order_type.value.upper()}",
            "volume": float(o.qty or 0),
            "price": float(o.limit_price or 0),
            "sl": float(o.stop_price or 0), "tp": 0,
            "time": str(o.created_at or "")[:16],
        } for o in orders]

    def place_order(self, symbol: str, side: str, volume: float,
                    entry=None, sl=None, tp=None, comment="Jarvis") -> dict:
        from alpaca.trading.requests import (MarketOrderRequest, LimitOrderRequest,
                                              TakeProfitRequest, StopLossRequest)
        from alpaca.trading.enums import OrderSide, TimeInForce
        os_val = OrderSide.BUY if side.lower() == "buy" else OrderSide.SELL
        tp_req = TakeProfitRequest(limit_price=str(tp)) if tp else None
        sl_req = StopLossRequest(stop_price=str(sl)) if sl else None
        if entry is None:
            req = MarketOrderRequest(symbol=symbol, qty=str(volume), side=os_val,
                                     time_in_force=TimeInForce.DAY,
                                     take_profit=tp_req, stop_loss=sl_req)
        else:
            req = LimitOrderRequest(symbol=symbol, qty=str(volume), side=os_val,
                                    limit_price=str(entry), time_in_force=TimeInForce.GTC,
                                    take_profit=tp_req, stop_loss=sl_req)
        order = self._client.submit_order(req)
        return {"ticket": str(order.id), "price": entry or 0, "volume": volume}

    def close_position(self, ticket) -> bool:
        try:
            self._client.close_position(str(ticket))
            return True
        except Exception as e:
            raise RuntimeError(str(e))

    def close_all(self):
        self._client.close_all_positions(cancel_orders=True)

    def close_symbol(self, symbol: str):
        self._client.close_position(symbol)

    def modify_position(self, ticket, sl=None, tp=None) -> bool:
        raise RuntimeError("Alpaca: modifier SL/TP directement non supporté. Utilisez close + retrade.")

    def get_price(self, symbol: str) -> tuple:
        raise RuntimeError("Utilisez quote <TICKER> pour le prix.")

    def get_history(self, n: int = 20) -> list:
        return []


# ─── Auto Trading ─────────────────────────────────────────────────────────────

def _auto_worker(symbol: str, yf_symbol: str, volume: float, interval: int,
                 score_buy: int, score_sell: int):
    from plugins import analysis
    global _broker
    job = _auto_jobs.get(symbol, {})
    open_ticket = None

    while job.get("running"):
        try:
            with _lock:
                if _broker is None:
                    break
                ind = analysis._compute(yf_symbol)
                if ind is None:
                    time.sleep(interval)
                    continue
                signal, score, _ = analysis._score(ind)
                price = ind.get("price", 0)
                atr = ind.get("atr") or (price * 0.01)

                positions = _broker.get_positions()
                sym_pos = [p for p in positions
                           if p["symbol"].upper() in (symbol.upper(), yf_symbol.upper())]

                if score >= score_buy and not sym_pos:
                    sl = round(price - 1.5 * atr, 5) if atr else None
                    tp = round(price + 2.5 * atr, 5) if atr else None
                    result = _broker.place_order(symbol, "buy", volume, sl=sl, tp=tp,
                                                 comment="Jarvis Auto")
                    open_ticket = result.get("ticket")
                    console.print(
                        f"\n[bold green][AUTO] BUY {symbol}[/bold green] "
                        f"@ ${price:.2f} | SL ${sl:.2f} | TP ${tp:.2f} "
                        f"| Score {score:+d} | Ticket {open_ticket}"
                    )

                elif score <= score_sell and sym_pos and open_ticket:
                    _broker.close_position(open_ticket)
                    console.print(
                        f"\n[bold red][AUTO] CLOSE {symbol}[/bold red] "
                        f"@ ${price:.2f} | Score {score:+d} | Ticket {open_ticket}"
                    )
                    open_ticket = None

        except Exception as e:
            console.print(f"\n[red][AUTO {symbol}] Erreur: {e}")

        time.sleep(interval)


# ─── Display helpers ──────────────────────────────────────────────────────────

def _show_positions(positions: list):
    if not positions:
        console.print("[muted]Aucune position ouverte.")
        return
    table = Table(title="Positions ouvertes", border_style="dim", header_style="bold cyan")
    table.add_column("Ticket", width=10)
    table.add_column("Symbole", width=9)
    table.add_column("Type", width=6)
    table.add_column("Volume", justify="right", width=8)
    table.add_column("Entrée", justify="right", width=12)
    table.add_column("Actuel", justify="right", width=12)
    table.add_column("SL", justify="right", width=12)
    table.add_column("TP", justify="right", width=12)
    table.add_column("P&L", justify="right", width=14)
    table.add_column("Ouvert le", style="muted", width=17)

    for p in positions:
        pnl = p.get("profit", 0) or 0
        c = "green" if pnl >= 0 else "red"
        sign = "+" if pnl >= 0 else ""
        type_c = "bull" if p["type"] == "BUY" else "bear"
        sl_str = f"${p['sl']:.2f}" if p.get("sl") else "—"
        tp_str = f"${p['tp']:.2f}" if p.get("tp") else "—"
        table.add_row(
            str(p["ticket"]),
            f"[bold]{p['symbol']}[/bold]",
            f"[{type_c}]{p['type']}[/{type_c}]",
            f"{p['volume']:.2f}",
            f"${p['price_open']:.4f}",
            f"${p['price_current']:.4f}",
            sl_str, tp_str,
            f"[{c}]{sign}${abs(pnl):.2f}[/{c}]",
            p.get("time", ""),
        )
    console.print(table)

    total = sum(p.get("profit", 0) or 0 for p in positions)
    c = "green" if total >= 0 else "red"
    sign = "+" if total >= 0 else ""
    console.print(f"  P&L total: [{c}]{sign}${abs(total):.2f}[/{c}]")


def _show_orders(orders: list):
    if not orders:
        console.print("[muted]Aucun ordre en attente.")
        return
    table = Table(title="Ordres en attente", border_style="dim", header_style="bold cyan")
    table.add_column("Ticket", width=10)
    table.add_column("Symbole", width=9)
    table.add_column("Type", width=14)
    table.add_column("Volume", justify="right", width=8)
    table.add_column("Prix", justify="right", width=12)
    table.add_column("SL", justify="right", width=12)
    table.add_column("TP", justify="right", width=12)
    table.add_column("Passé le", style="muted", width=17)
    for o in orders:
        sl_str = f"${o['sl']:.4f}" if o.get("sl") else "—"
        tp_str = f"${o['tp']:.4f}" if o.get("tp") else "—"
        table.add_row(str(o["ticket"]), o["symbol"], o["type"],
                      f"{o['volume']:.2f}", f"${o['price']:.4f}",
                      sl_str, tp_str, o.get("time", ""))
    console.print(table)


# ─── Commands ─────────────────────────────────────────────────────────────────

def cmd_connect(args: str):
    global _broker, _broker_type
    parts = args.strip().lower().split()
    broker_name = parts[0] if parts else ""

    if broker_name == "paper" or not broker_name:
        _broker = PaperBroker()
        _broker_type = "paper"
        info = _broker.account_info()
        console.print(Panel(
            f"[green]✓ Connecté — Paper Trading[/green]\n"
            f"Balance: [cyan]${info['balance']:,.2f}[/cyan] | "
            f"Mode simulation, aucun argent réel",
            border_style="green", expand=False
        ))

    elif broker_name == "mt5":
        if len(parts) < 4:
            console.print("[red]Usage: connect mt5 <LOGIN> <PASSWORD> <SERVER>")
            return
        try:
            b = MT5Broker()
            import MetaTrader5 as mt5_lib
            if not mt5_lib.initialize():
                console.print(f"[red]Impossible d'initialiser MT5 (est-il installé et lancé ?)")
                return
            if not mt5_lib.login(int(parts[1]), password=parts[2], server=parts[3]):
                console.print(f"[red]Login échoué: {mt5_lib.last_error()}")
                return
            b._mt5 = mt5_lib
            _broker = b
            _broker_type = "mt5"
            info = _broker.account_info()
            console.print(Panel(
                f"[green]✓ MetaTrader 5 — {info['server']}[/green]\n"
                f"Compte: [cyan]{info['login']}[/cyan] | "
                f"Balance: [cyan]${info['balance']:,.2f} {info['currency']}[/cyan] | "
                f"Levier: [cyan]{info['leverage']}[/cyan]",
                border_style="green", expand=False
            ))
        except Exception as e:
            console.print(f"[red]Erreur MT5: {e}")

    elif broker_name == "alpaca":
        if len(parts) < 3:
            console.print("[red]Usage: connect alpaca <API_KEY> <SECRET_KEY> [paper]")
            return
        try:
            b = AlpacaBroker()
            paper = len(parts) < 4 or parts[3] != "live"
            from alpaca.trading.client import TradingClient
            b._client = TradingClient(parts[1], parts[2], paper=paper)
            info_test = b.account_info()
            _broker = b
            _broker_type = "alpaca"
            console.print(Panel(
                f"[green]✓ Alpaca — {'Paper' if paper else 'Live'}[/green]\n"
                f"Compte: [cyan]{info_test['login']}[/cyan] | "
                f"Balance: [cyan]${info_test['balance']:,.2f}[/cyan]",
                border_style="green", expand=False
            ))
        except Exception as e:
            console.print(f"[red]Erreur Alpaca: {e}")

    else:
        console.print("[red]Broker inconnu. Options: paper | mt5 | alpaca")


def cmd_disconnect(args: str):
    global _broker, _broker_type
    if _broker is None:
        console.print("[muted]Aucun broker connecté")
        return
    try:
        _broker.disconnect()
    except Exception:
        pass
    name = _broker.name
    _broker = None
    _broker_type = None
    console.print(f"[yellow]✓ Déconnecté de {name}")


def cmd_account(args: str):
    if not _connected():
        return
    try:
        info = _broker.account_info()
        pnl_c = "green" if info["profit"] >= 0 else "red"
        sign = "+" if info["profit"] >= 0 else ""
        table = Table(show_header=False, border_style="dim", width=50)
        table.add_column("", style="bold cyan", width=20)
        table.add_column("")
        for k, v in [
            ("Broker", _broker.name),
            ("Compte", str(info["login"])),
            ("Serveur", info["server"]),
            ("Balance", f"${info['balance']:,.2f} {info['currency']}"),
            ("Équité", f"${info['equity']:,.2f}"),
            ("Marge libre", f"${info['free_margin']:,.2f}"),
            ("P&L flottant", f"[{pnl_c}]{sign}${abs(info['profit']):.2f}[/{pnl_c}]"),
            ("Levier", info["leverage"]),
        ]:
            table.add_row(k, str(v))
        console.print(Panel(table, title="[bold]Compte[/bold]", border_style="cyan"))
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_positions(args: str):
    if not _connected():
        return
    try:
        _show_positions(_broker.get_positions())
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_orders(args: str):
    if not _connected():
        return
    try:
        _show_orders(_broker.get_orders())
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_trade(args: str):
    if not _connected():
        return

    parts = args.strip().split()
    if len(parts) < 3:
        console.print(
            "[red]Usage: trade <SYMBOL> <buy|sell> <volume> [entry=X] [sl=X] [tp=X,Y,Z]\n"
            "[muted]Exemples:\n"
            "  trade XAUUSD buy 0.1 sl=1960 tp=1985\n"
            "  trade XAUUSD buy 0.3 entry=1970.50 sl=1960 tp=1985,1995,2005\n"
            "  trade AAPL sell 10 sl=175 tp=165,160"
        )
        return

    symbol = parts[0].upper()
    side = parts[1].lower()
    if side not in ("buy", "sell"):
        console.print("[red]Direction invalide. Utilisez buy ou sell.")
        return
    try:
        volume = float(parts[2])
    except ValueError:
        console.print("[red]Volume doit être un nombre (ex: 0.1)")
        return

    params = {}
    for p in parts[3:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.lower()] = v

    entry  = _safe(params.get("entry"))
    sl     = _safe(params.get("sl"))
    tps    = [_safe(t) for t in params.get("tp", "").split(",") if params.get("tp") and t.strip()]
    tps    = [t for t in tps if t is not None]

    try:
        tickets = []
        if len(tps) <= 1:
            tp = tps[0] if tps else None
            result = _broker.place_order(symbol, side, volume, entry=entry, sl=sl, tp=tp)
            tickets.append(result)
        else:
            vol_each = round(volume / len(tps), 4)
            for tp in tps:
                result = _broker.place_order(symbol, side, vol_each, entry=entry, sl=sl, tp=tp)
                tickets.append(result)

        table = Table(title=f"[bold green]Ordre(s) placé(s) — {symbol.upper()}[/bold green]",
                      border_style="green")
        table.add_column("Ticket", width=12)
        table.add_column("Type", width=8)
        table.add_column("Volume", justify="right", width=8)
        table.add_column("Prix", justify="right", width=12)
        table.add_column("SL", justify="right", width=12)
        table.add_column("TP", justify="right", width=12)
        for i, (r, tp) in enumerate(zip(tickets, tps if tps else [None])):
            tp_str = f"${tp:.4f}" if tp else "—"
            sl_str = f"${sl:.4f}" if sl else "—"
            table.add_row(
                str(r["ticket"]),
                side.upper(),
                f"{r['volume']:.2f}",
                f"${r['price']:.4f}" if r["price"] else "Market",
                sl_str, tp_str,
            )
        console.print(table)

    except Exception as e:
        console.print(f"[red]Erreur ordre: {e}")


def cmd_close(args: str):
    if not _connected():
        return
    arg = args.strip()
    if not arg:
        console.print("[red]Usage: close <TICKET> | close all | close <SYMBOL>")
        return
    try:
        if arg.lower() == "all":
            _broker.close_all()
            console.print("[yellow]✓ Toutes les positions fermées")
        elif arg.isdigit():
            _broker.close_position(int(arg))
            console.print(f"[yellow]✓ Position {arg} fermée")
        else:
            _broker.close_symbol(arg.upper())
            console.print(f"[yellow]✓ Positions {arg.upper()} fermées")
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_modify(args: str):
    if not _connected():
        return
    parts = args.strip().split()
    if not parts:
        console.print("[red]Usage: modify <TICKET> [sl=X] [tp=X]")
        return
    ticket = parts[0]
    params = {}
    for p in parts[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.lower()] = _safe(v)
    try:
        _broker.modify_position(int(ticket) if ticket.isdigit() else ticket,
                                 sl=params.get("sl"), tp=params.get("tp"))
        console.print(f"[green]✓ Position {ticket} modifiée")
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_history(args: str):
    if not _connected():
        return
    n = int(args.strip()) if args.strip().isdigit() else 20
    try:
        trades = _broker.get_history(n)
        if not trades:
            console.print("[muted]Aucun historique disponible")
            return
        table = Table(title=f"Historique ({len(trades)} trades)", border_style="dim", header_style="bold cyan")
        table.add_column("Ticket", width=10)
        table.add_column("Symbole", width=9)
        table.add_column("Type", width=6)
        table.add_column("Volume", justify="right", width=8)
        table.add_column("Sortie", justify="right", width=12)
        table.add_column("P&L", justify="right", width=14)
        table.add_column("Fermé le", style="muted", width=17)
        for t in trades:
            pnl = t.get("profit", 0) or 0
            c = "green" if pnl >= 0 else "red"
            sign = "+" if pnl >= 0 else ""
            table.add_row(
                str(t.get("ticket", "")), t.get("symbol", ""), t.get("type", ""),
                f"{t.get('volume', 0):.2f}",
                f"${t.get('price_close', 0):.4f}",
                f"[{c}]{sign}${abs(pnl):.2f}[/{c}]",
                t.get("closed", ""),
            )
        console.print(table)
        total = sum(t.get("profit", 0) or 0 for t in trades)
        c = "green" if total >= 0 else "red"
        sign = "+" if total >= 0 else ""
        console.print(f"  P&L total période: [{c}]{sign}${abs(total):.2f}[/{c}]")
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_auto(args: str):
    if not _connected():
        return
    parts = args.strip().split()
    if not parts:
        console.print(
            "[red]Usage: auto <SYMBOL> [volume=0.1] [interval_min=15] [score_buy=3] [score_sell=-3]\n"
            "[muted]Exemples:\n"
            "  auto XAUUSD 0.1\n"
            "  auto AAPL 5 interval_min=30 score_buy=4"
        )
        return

    symbol = parts[0].upper()
    volume = float(parts[1]) if len(parts) > 1 else 0.1
    params = {}
    for p in parts[2:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k] = v

    interval = int(params.get("interval_min", 15)) * 60
    score_buy = int(params.get("score_buy", 3))
    score_sell = int(params.get("score_sell", -3))

    yf_symbol_map = {
        "XAUUSD": "GC=F", "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X",
        "USDJPY": "USDJPY=X", "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD",
    }
    yf_symbol = yf_symbol_map.get(symbol, symbol)

    if symbol in _auto_jobs and _auto_jobs[symbol].get("running"):
        console.print(f"[yellow]Auto trading déjà actif pour {symbol}. Tapez autooff {symbol} d'abord.")
        return

    job = {"running": True, "volume": volume, "interval": interval,
           "score_buy": score_buy, "score_sell": score_sell, "yf_symbol": yf_symbol}
    _auto_jobs[symbol] = job

    t = threading.Thread(
        target=_auto_worker,
        args=(symbol, yf_symbol, volume, interval, score_buy, score_sell),
        daemon=True
    )
    t.start()
    job["thread"] = t

    console.print(Panel(
        f"[green]✓ Auto trading démarré[/green]\n"
        f"Symbole:  [cyan]{symbol}[/cyan] (données: {yf_symbol})\n"
        f"Volume:   [cyan]{volume}[/cyan]\n"
        f"Intervalle: [cyan]{interval//60} min[/cyan]\n"
        f"Seuil BUY: score ≥ [bull]{score_buy}[/bull] | "
        f"Seuil CLOSE: score ≤ [bear]{score_sell}[/bear]\n"
        f"SL auto: 1.5× ATR | TP auto: 2.5× ATR",
        border_style="green", expand=False, title="Auto Trading"
    ))
    console.print("[muted]Tapez autostatus pour voir les jobs actifs, autooff pour arrêter[/muted]")


def cmd_autooff(args: str):
    symbol = args.strip().upper()
    if not symbol:
        for s in list(_auto_jobs.keys()):
            _auto_jobs[s]["running"] = False
        _auto_jobs.clear()
        console.print("[yellow]✓ Tous les auto trades arrêtés")
        return
    if symbol in _auto_jobs:
        _auto_jobs[symbol]["running"] = False
        del _auto_jobs[symbol]
        console.print(f"[yellow]✓ Auto trading {symbol} arrêté")
    else:
        console.print(f"[muted]{symbol} n'a pas de job actif")


def cmd_autostatus(args: str):
    active = {s: j for s, j in _auto_jobs.items() if j.get("running")}
    if not active:
        console.print("[muted]Aucun auto trading actif")
        return
    table = Table(title="Auto Trading actif", border_style="dim", header_style="bold cyan")
    table.add_column("Symbole", width=10)
    table.add_column("Volume", justify="right", width=8)
    table.add_column("Intervalle", justify="right", width=12)
    table.add_column("Seuil BUY", justify="center", width=12)
    table.add_column("Seuil CLOSE", justify="center", width=12)
    for sym, j in active.items():
        table.add_row(
            f"[bold]{sym}[/bold]",
            str(j["volume"]),
            f"{j['interval']//60} min",
            f"[bull]≥ {j['score_buy']}[/bull]",
            f"[bear]≤ {j['score_sell']}[/bear]",
        )
    console.print(table)
