import json
import uuid
from pathlib import Path
from datetime import date
import yfinance as yf
import ta
from rich.table import Table
from rich.panel import Panel
from core.display import console

_FILE = Path(__file__).parent.parent / "data" / "alerts.json"

ALERT_TYPES = {
    "price_above": "Prix au-dessus de",
    "price_below": "Prix en-dessous de",
    "rsi_above":   "RSI au-dessus de",
    "rsi_below":   "RSI en-dessous de",
    "macd_bull":   "MACD bullish crossover",
    "macd_bear":   "MACD bearish crossover",
}


def _load() -> list:
    if not _FILE.exists():
        return []
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(data: list):
    _FILE.parent.mkdir(exist_ok=True)
    _FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def cmd_alert(args: str):
    parts = args.strip().split()
    if len(parts) < 2:
        console.print(f"[red]Usage: alert <TICKER> <TYPE> [VALEUR]\n[muted]Types: {', '.join(ALERT_TYPES)}")
        return
    ticker = parts[0].upper()
    atype = parts[1].lower()
    if atype not in ALERT_TYPES:
        console.print(f"[red]Type invalide. Options: {', '.join(ALERT_TYPES)}")
        return
    value = None
    if atype in {"price_above", "price_below", "rsi_above", "rsi_below"}:
        if len(parts) < 3:
            console.print("[red]Ce type nécessite une valeur numérique")
            return
        try:
            value = float(parts[2])
        except ValueError:
            console.print("[red]Valeur doit être un nombre")
            return

    alerts = _load()
    alert = {"id": str(uuid.uuid4())[:8], "ticker": ticker, "type": atype,
              "value": value, "created": str(date.today()), "triggered": False}
    alerts.append(alert)
    _save(alerts)
    val_str = f" {value}" if value is not None else ""
    console.print(f"[green]✓ [{alert['id']}] {ticker} — {ALERT_TYPES[atype]}{val_str}")


def cmd_alerts(args: str):
    active = [a for a in _load() if not a.get("triggered")]
    if not active:
        console.print("[muted]Aucune alerte. Utilisez [bold]alert[/bold] pour en créer.")
        return
    table = Table(title="Alertes actives", border_style="dim", header_style="bold cyan")
    table.add_column("ID", width=10)
    table.add_column("Ticker", width=8)
    table.add_column("Type", width=18)
    table.add_column("Valeur", justify="right", width=10)
    table.add_column("Créée", style="muted", width=12)
    for a in active:
        table.add_row(a["id"], a["ticker"], ALERT_TYPES.get(a["type"], a["type"]),
                      str(a["value"]) if a.get("value") is not None else "—", a.get("created", ""))
    console.print(table)


def cmd_delalert(args: str):
    aid = args.strip()
    if not aid:
        console.print("[red]Usage: delalert <ID>")
        return
    alerts = _load()
    new = [a for a in alerts if a["id"] != aid]
    if len(new) == len(alerts):
        console.print(f"[red]ID '{aid}' non trouvé")
        return
    _save(new)
    console.print(f"[yellow]✓ Alerte {aid} supprimée")


def cmd_check(args: str):
    alerts = _load()
    active = [a for a in alerts if not a.get("triggered")]
    if not active:
        console.print("[muted]Aucune alerte active")
        return

    triggered = []
    with console.status("Vérification..."):
        for ticker in {a["ticker"] for a in active}:
            t_alerts = [a for a in active if a["ticker"] == ticker]
            price = rsi_val = macd_val = macd_sig = prev_macd = prev_sig = None
            try:
                needs_price = any(a["type"] in {"price_above", "price_below"} for a in t_alerts)
                needs_ind   = any(a["type"] in {"rsi_above", "rsi_below", "macd_bull", "macd_bear"} for a in t_alerts)
                if needs_price:
                    price = yf.Ticker(ticker).fast_info.last_price
                if needs_ind:
                    df = yf.Ticker(ticker).history(period="3mo")
                    close = df["Close"]
                    rsi_s = ta.momentum.RSIIndicator(close, window=14).rsi()
                    rsi_val = float(rsi_s.iloc[-1])
                    macd_ind = ta.trend.MACD(close)
                    macd_val  = float(macd_ind.macd().iloc[-1])
                    macd_sig  = float(macd_ind.macd_signal().iloc[-1])
                    prev_macd = float(macd_ind.macd().iloc[-2])
                    prev_sig  = float(macd_ind.macd_signal().iloc[-2])
            except Exception:
                continue

            for a in t_alerts:
                v = a.get("value")
                fired = (
                    (a["type"] == "price_above" and price and v and price > v) or
                    (a["type"] == "price_below" and price and v and price < v) or
                    (a["type"] == "rsi_above"   and rsi_val and v and rsi_val > v) or
                    (a["type"] == "rsi_below"   and rsi_val and v and rsi_val < v) or
                    (a["type"] == "macd_bull"   and macd_val and macd_sig and prev_macd < prev_sig and macd_val > macd_sig) or
                    (a["type"] == "macd_bear"   and macd_val and macd_sig and prev_macd > prev_sig and macd_val < macd_sig)
                )
                if fired:
                    a["triggered"] = True
                    triggered.append(a)

    _save(alerts)

    if not triggered:
        console.print(f"[muted]Aucune alerte déclenchée ({len(active)} vérifiées)")
        return

    table = Table(title="[bold red]ALERTES DÉCLENCHÉES[/bold red]", border_style="red")
    table.add_column("ID", width=10)
    table.add_column("Ticker", style="bold", width=8)
    table.add_column("Type", width=20)
    table.add_column("Seuil", justify="right", width=12)
    for a in triggered:
        table.add_row(a["id"], a["ticker"], ALERT_TYPES.get(a["type"], a["type"]),
                      str(a["value"]) if a.get("value") is not None else "—")
    console.print(table)
