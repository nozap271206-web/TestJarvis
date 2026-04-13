import json
from pathlib import Path
from datetime import date
import yfinance as yf
from rich.table import Table
from rich.panel import Panel
from core.display import console, fmt_pct, sparkline

_FILE = Path(__file__).parent.parent / "data" / "portfolio.json"


def _load() -> dict:
    if not _FILE.exists():
        return {"positions": {}}
    try:
        return json.loads(_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"positions": {}}


def _save(data: dict):
    _FILE.parent.mkdir(exist_ok=True)
    _FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _fetch_prices(tickers: list) -> dict:
    prices = {}
    if not tickers:
        return prices
    try:
        if len(tickers) == 1:
            df = yf.Ticker(tickers[0]).history(period="2d")
            prices[tickers[0]] = float(df["Close"].dropna().iloc[-1]) if not df.empty else None
        else:
            raw = yf.download(tickers, period="2d", progress=False, auto_adjust=True)
            for t in tickers:
                try:
                    prices[t] = float(raw["Close"][t].dropna().iloc[-1])
                except Exception:
                    prices[t] = None
    except Exception:
        pass
    return prices


def cmd_portfolio(args: str):
    data = _load()
    positions = data.get("positions", {})
    if not positions:
        console.print("[muted]Portfolio vide. Utilisez [bold]add TICKER QTY PRICE[/bold]")
        return

    tickers = list(positions.keys())
    with console.status("Récupération des prix..."):
        prices = _fetch_prices(tickers)
        sparks = {}
        for t in tickers:
            try:
                h = yf.Ticker(t).history(period="1mo")["Close"].tolist()
                sparks[t] = sparkline(h, width=10)
            except Exception:
                sparks[t] = "─" * 10

    table = Table(title="[bold]Portfolio[/bold]", border_style="dim", header_style="bold cyan")
    table.add_column("Ticker", width=8)
    table.add_column("Qté", justify="right", width=10)
    table.add_column("Achat", justify="right", width=10)
    table.add_column("Actuel", justify="right", width=10)
    table.add_column("Valeur", justify="right", width=14)
    table.add_column("P&L $", justify="right", width=14)
    table.add_column("P&L %", justify="right", width=10)
    table.add_column("1M", width=12)

    total_cost = total_value = 0

    for ticker, pos in positions.items():
        qty, avg = pos["qty"], pos["avg_price"]
        cost = qty * avg
        current = prices.get(ticker)
        total_cost += cost

        if current:
            value = qty * current
            pnl = value - cost
            pnl_pct = pnl / cost * 100
            total_value += value
            c = "green" if pnl >= 0 else "red"
            sign = "+" if pnl >= 0 else ""
            table.add_row(
                f"[bold]{ticker}[/bold]",
                f"{qty:,.2f}",
                f"${avg:.2f}",
                f"${current:.2f}",
                f"${value:,.2f}",
                f"[{c}]{sign}${abs(pnl):,.2f}[/{c}]",
                fmt_pct(pnl_pct),
                sparks.get(ticker, ""),
            )
        else:
            table.add_row(
                f"[bold]{ticker}[/bold]",
                f"{qty:,.2f}",
                f"${avg:.2f}",
                "[muted]N/A[/muted]",
                f"${cost:,.2f}",
                "[muted]N/A[/muted]",
                "[muted]N/A[/muted]",
                sparks.get(ticker, ""),
            )

    console.print(table)

    if total_value > 0:
        pnl = total_value - total_cost
        pnl_pct = pnl / total_cost * 100
        c = "green" if pnl >= 0 else "red"
        sign = "+" if pnl >= 0 else ""
        console.print(
            f"\n  Investi: [cyan]${total_cost:,.2f}[/cyan] | "
            f"Valeur: [cyan]${total_value:,.2f}[/cyan] | "
            f"P&L: [{c}]{sign}${abs(pnl):,.2f} ({sign}{pnl_pct:.2f}%)[/{c}]"
        )


def cmd_add(args: str):
    parts = args.strip().split()
    if len(parts) < 3:
        console.print("[red]Usage: add <TICKER> <QTY> <PRIX_ACHAT>")
        return
    ticker = parts[0].upper()
    try:
        qty = float(parts[1])
        price = float(parts[2])
    except ValueError:
        console.print("[red]Quantité et prix doivent être des nombres")
        return

    data = _load()
    positions = data.setdefault("positions", {})

    if ticker in positions:
        old_qty = positions[ticker]["qty"]
        old_price = positions[ticker]["avg_price"]
        new_qty = old_qty + qty
        new_avg = (old_qty * old_price + qty * price) / new_qty
        positions[ticker]["qty"] = new_qty
        positions[ticker]["avg_price"] = round(new_avg, 4)
        console.print(f"[green]✓ {ticker} mis à jour: {new_qty:,.2f} @ ${new_avg:.2f} (PRU pondéré)")
    else:
        positions[ticker] = {"qty": qty, "avg_price": price, "date_added": str(date.today())}
        console.print(f"[green]✓ {ticker}: {qty:,.2f} @ ${price:.2f} ajouté")

    _save(data)


def cmd_remove(args: str):
    ticker = args.strip().upper().split()[0] if args.strip() else ""
    if not ticker:
        console.print("[red]Usage: remove <TICKER>")
        return
    data = _load()
    if ticker not in data.get("positions", {}):
        console.print(f"[red]{ticker} non trouvé dans le portfolio")
        return
    del data["positions"][ticker]
    _save(data)
    console.print(f"[yellow]✓ {ticker} supprimé")


def cmd_pnl(args: str):
    data = _load()
    positions = data.get("positions", {})
    if not positions:
        console.print("[muted]Portfolio vide.")
        return

    tickers = list(positions.keys())
    with console.status("Récupération des données..."):
        prices = _fetch_prices(tickers)
        sectors = {}
        for t in tickers:
            try:
                info = yf.Ticker(t).info
                sectors[t] = info.get("sector", "N/A")
            except Exception:
                sectors[t] = "N/A"

    table = Table(title="[bold]P&L Détaillé[/bold]", border_style="dim", header_style="bold cyan")
    table.add_column("Ticker", width=8)
    table.add_column("Secteur", width=18)
    table.add_column("Qté", justify="right", width=10)
    table.add_column("PRU", justify="right", width=10)
    table.add_column("Actuel", justify="right", width=10)
    table.add_column("Coût", justify="right", width=14)
    table.add_column("Valeur", justify="right", width=14)
    table.add_column("P&L", justify="right", width=20)

    total_cost = total_value = 0
    sector_exposure: dict[str, float] = {}

    for ticker, pos in positions.items():
        qty, avg = pos["qty"], pos["avg_price"]
        cost = qty * avg
        current = prices.get(ticker)
        sector = sectors.get(ticker, "N/A")
        total_cost += cost

        if current:
            value = qty * current
            pnl = value - cost
            pnl_pct = pnl / cost * 100
            total_value += value
            sector_exposure[sector] = sector_exposure.get(sector, 0) + value
            c = "green" if pnl >= 0 else "red"
            sign = "+" if pnl >= 0 else ""
            table.add_row(
                f"[bold]{ticker}[/bold]", sector,
                f"{qty:,.2f}", f"${avg:.2f}", f"${current:.2f}",
                f"${cost:,.2f}", f"${value:,.2f}",
                f"[{c}]{sign}${abs(pnl):,.2f} ({sign}{pnl_pct:.1f}%)[/{c}]",
            )
        else:
            table.add_row(
                f"[bold]{ticker}[/bold]", sector,
                f"{qty:,.2f}", f"${avg:.2f}", "[muted]N/A[/muted]",
                f"${cost:,.2f}", "[muted]N/A[/muted]", "[muted]N/A[/muted]",
            )

    console.print(table)

    if total_value > 0:
        pnl = total_value - total_cost
        pnl_pct = pnl / total_cost * 100
        c = "green" if pnl >= 0 else "red"
        sign = "+" if pnl >= 0 else ""
        console.print(
            f"\n  [bold]Total:[/bold] Investi [cyan]${total_cost:,.2f}[/cyan] → "
            f"Valeur [cyan]${total_value:,.2f}[/cyan] | "
            f"P&L [{c}]{sign}${abs(pnl):,.2f} ({sign}{pnl_pct:.1f}%)[/{c}]"
        )

        if sector_exposure:
            st = Table(title="Exposition sectorielle", border_style="dim", header_style="bold")
            st.add_column("Secteur", style="cyan", width=25)
            st.add_column("Valeur", justify="right", width=14)
            st.add_column("Poids", justify="right", width=8)
            for sec, val in sorted(sector_exposure.items(), key=lambda x: -x[1]):
                pct = val / total_value * 100
                st.add_row(sec, f"${val:,.2f}", f"{pct:.1f}%")
            console.print(st)
