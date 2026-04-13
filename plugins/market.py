import yfinance as yf
from rich.table import Table
from rich.panel import Panel
from core.display import console, fmt_pct


def cmd_quote(args: str):
    tickers = [t.upper() for t in args.split()] if args.strip() else []
    if not tickers:
        console.print("[red]Usage: quote <TICKER> [TICKER2 ...]")
        return

    table = Table(border_style="dim", header_style="bold cyan")
    table.add_column("Ticker", width=8)
    table.add_column("Prix", justify="right", width=12)
    table.add_column("Var $", justify="right", width=10)
    table.add_column("Var %", justify="right", width=10)
    table.add_column("Vol. 3M moy.", justify="right", width=15)
    table.add_column("52W Low", justify="right", width=10)
    table.add_column("52W High", justify="right", width=10)

    for ticker in tickers:
        try:
            fi = yf.Ticker(ticker).fast_info
            price = fi.last_price or 0
            prev = fi.previous_close or price
            chg = price - prev
            pct = (chg / prev * 100) if prev else 0
            c = "green" if chg >= 0 else "red"
            sign = "+" if chg >= 0 else ""
            vol = getattr(fi, "three_month_average_volume", None)
            table.add_row(
                f"[bold]{ticker}[/bold]",
                f"${price:.2f}",
                f"[{c}]{sign}{chg:.2f}[/{c}]",
                fmt_pct(pct),
                f"{int(vol):,}" if vol else "N/A",
                f"${fi.year_low:.2f}" if fi.year_low else "N/A",
                f"${fi.year_high:.2f}" if fi.year_high else "N/A",
            )
        except Exception:
            table.add_row(f"[red]{ticker}[/red]", "-", "-", "-", "-", "-", "-")

    console.print(table)


def cmd_info(args: str):
    parts = args.strip().upper().split()
    if not parts:
        console.print("[red]Usage: info <TICKER>")
        return
    ticker = parts[0]
    try:
        info = yf.Ticker(ticker).info
        cap = info.get("marketCap", 0) or 0
        cap_str = (
            f"${cap/1e12:.2f}T" if cap > 1e12
            else f"${cap/1e9:.2f}B" if cap > 1e9
            else f"${cap/1e6:.2f}M" if cap > 1e6
            else "N/A"
        )
        pe = info.get("trailingPE")
        div = info.get("dividendYield", 0) or 0

        table = Table(show_header=False, border_style="dim", width=55)
        table.add_column("", style="bold cyan", width=20)
        table.add_column("")
        for k, v in [
            ("Société", info.get("longName", "N/A")),
            ("Secteur", info.get("sector", "N/A")),
            ("Industrie", info.get("industry", "N/A")),
            ("Pays", info.get("country", "N/A")),
            ("Market Cap", cap_str),
            ("P/E (TTM)", f"{pe:.2f}" if pe else "N/A"),
            ("EPS (TTM)", f"${info.get('trailingEps', 'N/A')}"),
            ("Dividende", f"{div*100:.2f}%" if div else "N/A"),
            ("Beta", f"{info.get('beta', 'N/A')}"),
            ("Employés", f"{info.get('fullTimeEmployees', 0):,}" if info.get("fullTimeEmployees") else "N/A"),
        ]:
            table.add_row(k, str(v))
        console.print(Panel(table, title=f"[bold cyan]{ticker}[/bold cyan]", border_style="cyan"))
        desc = info.get("longBusinessSummary", "")
        if desc:
            console.print(Panel(desc[:500] + ("…" if len(desc) > 500 else ""), border_style="dim", title="Description"))
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_history(args: str):
    parts = args.strip().upper().split()
    if not parts:
        console.print("[red]Usage: history <TICKER> [1d|5d|1mo|3mo|6mo|1y|2y|5y]")
        return
    ticker = parts[0]
    period = parts[1] if len(parts) > 1 else "3mo"
    valid = {"1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y"}
    if period not in valid:
        console.print(f"[red]Période invalide. Options: {', '.join(sorted(valid))}")
        return
    try:
        df = yf.Ticker(ticker).history(period=period)
        if df.empty:
            console.print(f"[red]Aucune donnée pour {ticker}")
            return
        table = Table(title=f"[bold]{ticker}[/bold] — {period}", border_style="dim")
        table.add_column("Date", style="muted", width=12)
        table.add_column("Open", justify="right", width=10)
        table.add_column("High", justify="right", width=10)
        table.add_column("Low", justify="right", width=10)
        table.add_column("Close", justify="right", width=10)
        table.add_column("Volume", justify="right", width=14)
        table.add_column("Var %", justify="right", width=9)
        for date, row in df.tail(25).iterrows():
            chg = (row["Close"] - row["Open"]) / row["Open"] * 100
            c = "green" if chg >= 0 else "red"
            sign = "+" if chg >= 0 else ""
            table.add_row(
                str(date.date()),
                f"${row['Open']:.2f}", f"${row['High']:.2f}",
                f"${row['Low']:.2f}", f"${row['Close']:.2f}",
                f"{int(row['Volume']):,}",
                f"[{c}]{sign}{chg:.2f}%[/{c}]",
            )
        console.print(table)
        if len(df) > 25:
            console.print(f"[muted](25 dernières sur {len(df)} entrées)[/muted]")
    except Exception as e:
        console.print(f"[red]Erreur: {e}")
