import json
import math
from pathlib import Path
import yfinance as yf
import ta
from rich.table import Table
from rich.panel import Panel
from core.display import console, fmt_pct, fmt_signal, fmt_rsi

_WL_FILE = Path(__file__).parent.parent / "data" / "watchlist.json"

_DEFAULT_WL = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "BRK-B",
    "JPM", "V", "UNH", "XOM", "JNJ", "WMT", "PG", "MA", "CVX", "HD",
    "MRK", "ABBV", "LLY", "KO", "PEP", "COST", "AVGO",
    "SPY", "QQQ", "IWM", "GLD", "TLT",
    "BTC-USD", "ETH-USD", "SOL-USD",
    "GC=F",
]

FILTERS = {
    "oversold":   "RSI < 30 (survendu)",
    "overbought": "RSI > 70 (suracheté)",
    "trending":   "Prix > EMA200 (tendance haussière LT)",
    "macd":       "MACD bullish crossover",
    "breakdown":  "Prix < EMA50 et RSI < 45",
    "all":        "Tous les actifs avec métriques clés",
}


def _load_wl() -> list:
    if _WL_FILE.exists():
        try:
            return json.loads(_WL_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return _DEFAULT_WL.copy()


def _save_wl(wl: list):
    _WL_FILE.parent.mkdir(exist_ok=True)
    _WL_FILE.write_text(json.dumps(wl), encoding="utf-8")


def _safe(v):
    if v is None:
        return None
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _scan(watchlist: list) -> list:
    results = []
    with console.status(f"Scan de {len(watchlist)} actifs..."):
        try:
            raw = yf.download(watchlist, period="1y", progress=False, auto_adjust=True)
        except Exception as e:
            console.print(f"[red]Erreur download: {e}")
            return []

        for ticker in watchlist:
            try:
                if len(watchlist) == 1:
                    close = raw["Close"].dropna() if "Close" in raw.columns else None
                    high  = raw["High"].dropna()  if "High" in raw.columns else None
                    low   = raw["Low"].dropna()   if "Low" in raw.columns else None
                else:
                    close = raw["Close"][ticker].dropna() if ticker in raw["Close"].columns else None
                    high  = raw["High"][ticker].dropna()  if ticker in raw["High"].columns else None
                    low   = raw["Low"][ticker].dropna()   if ticker in raw["Low"].columns else None

                if close is None or len(close) < 20:
                    continue

                rsi_val = _safe(ta.momentum.RSIIndicator(close, window=14).rsi().iloc[-1])

                macd_ind  = ta.trend.MACD(close)
                macd_val  = _safe(macd_ind.macd().iloc[-1])
                macd_sig  = _safe(macd_ind.macd_signal().iloc[-1])
                prev_macd = _safe(macd_ind.macd().iloc[-2]) if len(close) >= 2 else None
                prev_sig  = _safe(macd_ind.macd_signal().iloc[-2]) if len(close) >= 2 else None

                ema200_v = _safe(ta.trend.EMAIndicator(close, window=200).ema_indicator().iloc[-1]) if len(close) >= 200 else None
                ema50_v  = _safe(ta.trend.EMAIndicator(close, window=50).ema_indicator().iloc[-1])

                price = _safe(close.iloc[-1])
                prev  = _safe(close.iloc[-2]) if len(close) >= 2 else None
                chg_pct = (price - prev) / prev * 100 if price and prev else None

                results.append({
                    "ticker": ticker, "price": price, "chg_pct": chg_pct,
                    "rsi": rsi_val, "macd": macd_val, "macd_sig": macd_sig,
                    "prev_macd": prev_macd, "prev_sig": prev_sig,
                    "ema50": ema50_v, "ema200": ema200_v,
                })
            except Exception:
                continue
    return results


def _display_results(results: list, title: str):
    if not results:
        console.print(f"[muted]Aucun actif correspondant — '{title}'")
        return
    table = Table(title=f"[bold]{title}[/bold] — {len(results)} résultat(s)", border_style="dim", header_style="bold cyan")
    table.add_column("Ticker", width=9)
    table.add_column("Prix", justify="right", width=12)
    table.add_column("Var %", justify="right", width=9)
    table.add_column("RSI", justify="right", width=8)
    table.add_column("MACD", justify="center", width=10)
    table.add_column("vs EMA50", justify="right", width=10)
    table.add_column("vs EMA200", justify="right", width=10)

    for r in results:
        p, rsi = r["price"], r["rsi"]
        macd, msig = r["macd"], r["macd_sig"]
        ema50, ema200, chg = r["ema50"], r["ema200"], r["chg_pct"]

        macd_str  = ("[bull]BULL[/bull]" if macd > msig else "[bear]BEAR[/bear]") if macd and msig else "[muted]N/A[/muted]"
        ema50_str = (f"[bull]+{(p-ema50)/ema50*100:.1f}%[/bull]" if p > ema50 else f"[bear]{(p-ema50)/ema50*100:.1f}%[/bear]") if ema50 and p else "[muted]N/A[/muted]"
        ema200_str = (f"[bull]+{(p-ema200)/ema200*100:.1f}%[/bull]" if p > ema200 else f"[bear]{(p-ema200)/ema200*100:.1f}%[/bear]") if ema200 and p else "[muted]N/A[/muted]"

        table.add_row(
            f"[bold]{r['ticker']}[/bold]",
            f"${p:.2f}" if p else "N/A",
            fmt_pct(chg) if chg is not None else "[muted]N/A[/muted]",
            fmt_rsi(rsi) if rsi is not None else "[muted]N/A[/muted]",
            macd_str, ema50_str, ema200_str,
        )
    console.print(table)


def cmd_screen(args: str):
    filter_type = args.strip().lower().split()[0] if args.strip() else "all"

    if filter_type not in FILTERS:
        table = Table(show_header=False, border_style="dim")
        table.add_column("Filtre", style="bold cyan", width=14)
        table.add_column("Description")
        for k, v in FILTERS.items():
            table.add_row(k, v)
        console.print(Panel(table, title="Filtres disponibles", border_style="dim"))
        return

    all_data = _scan(_load_wl())

    if filter_type == "oversold":
        filtered = sorted([r for r in all_data if r["rsi"] and r["rsi"] < 30], key=lambda x: x["rsi"])
        _display_results(filtered, "Oversold (RSI < 30)")
    elif filter_type == "overbought":
        filtered = sorted([r for r in all_data if r["rsi"] and r["rsi"] > 70], key=lambda x: -x["rsi"])
        _display_results(filtered, "Overbought (RSI > 70)")
    elif filter_type == "trending":
        filtered = sorted(
            [r for r in all_data if r["price"] and r["ema200"] and r["price"] > r["ema200"]],
            key=lambda x: -(x["price"] - x["ema200"]) / x["ema200"]
        )
        _display_results(filtered, "Trending (Prix > EMA200)")
    elif filter_type == "macd":
        filtered = [
            r for r in all_data
            if r["macd"] and r["macd_sig"] and r["prev_macd"] and r["prev_sig"]
            and r["prev_macd"] < r["prev_sig"] and r["macd"] > r["macd_sig"]
        ]
        _display_results(filtered, "MACD Bullish Crossover")
    elif filter_type == "breakdown":
        filtered = sorted(
            [r for r in all_data if r["price"] and r["ema50"] and r["price"] < r["ema50"] and r["rsi"] and r["rsi"] < 45],
            key=lambda x: x["rsi"] or 50
        )
        _display_results(filtered, "Breakdown (Prix < EMA50 + RSI < 45)")
    elif filter_type == "all":
        _display_results(all_data, "Watchlist complète")


def cmd_watchlist(args: str):
    parts = args.strip().split()
    wl = _load_wl()

    if not parts or parts[0] == "list":
        table = Table(title=f"Watchlist ({len(wl)} actifs)", border_style="dim")
        for _ in range(6):
            table.add_column("", style="bold cyan")
        row_data = []
        for t in wl:
            row_data.append(t)
            if len(row_data) == 6:
                table.add_row(*row_data)
                row_data = []
        if row_data:
            table.add_row(*row_data + [""] * (6 - len(row_data)))
        console.print(table)
    elif parts[0] == "add" and len(parts) > 1:
        added = [t.upper() for t in parts[1:] if t.upper() not in wl]
        wl.extend(added)
        _save_wl(wl)
        console.print(f"[green]✓ Ajouté: {', '.join(added)}" if added else "[muted]Déjà présent")
    elif parts[0] == "remove" and len(parts) > 1:
        removed = [t.upper() for t in parts[1:] if t.upper() in wl]
        for t in removed:
            wl.remove(t)
        _save_wl(wl)
        console.print(f"[yellow]✓ Supprimé: {', '.join(removed)}" if removed else "[muted]Non trouvé")
    elif parts[0] == "reset":
        _save_wl(_DEFAULT_WL.copy())
        console.print("[yellow]✓ Watchlist réinitialisée")
    else:
        console.print("[red]Usage: watchlist [list|add <T>|remove <T>|reset]")
