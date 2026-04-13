import yfinance as yf
from datetime import datetime
from rich.table import Table
from rich.panel import Panel
from core.display import console
import core.config as config

_POS = {"profit", "growth", "bull", "buy", "beat", "upgrade", "surge", "gain",
        "record", "strong", "rise", "rally", "jump", "soar", "boost"}
_NEG = {"loss", "decline", "bear", "sell", "miss", "downgrade", "plunge", "fall",
        "weak", "cut", "crash", "warning", "risk", "drop", "slump", "fear"}


def _score_headline(text: str) -> float:
    t = text.lower()
    pos = sum(1 for w in _POS if w in t)
    neg = sum(1 for w in _NEG if w in t)
    total = pos + neg
    return (pos - neg) / total if total else 0.0


def _fmt_date(ts) -> str:
    try:
        return datetime.fromtimestamp(int(ts)).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(ts)


def _get_news_finnhub(ticker: str, n: int) -> list | None:
    key = config.get("FINNHUB_API_KEY")
    if not key:
        return None
    try:
        import finnhub
        client = finnhub.Client(api_key=key)
        from datetime import date, timedelta
        end = date.today().strftime("%Y-%m-%d")
        start = (date.today() - timedelta(days=30)).strftime("%Y-%m-%d")
        items = client.company_news(ticker, _from=start, to=end)
        return items[:n] if items else []
    except Exception:
        return None


def cmd_news(args: str):
    parts = args.strip().upper().split()
    if not parts:
        console.print("[red]Usage: news <TICKER> [nombre=5]")
        return
    ticker = parts[0]
    n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 5

    with console.status(f"Récupération des news {ticker}..."):
        finnhub_news = _get_news_finnhub(ticker, n)

    if finnhub_news is not None and finnhub_news:
        table = Table(title=f"[bold]News {ticker}[/bold] — Finnhub", border_style="dim", show_lines=True)
        table.add_column("Date", style="muted", width=17)
        table.add_column("Source", width=14)
        table.add_column("Titre", width=60)
        table.add_column("Sentiment", justify="center", width=10)
        for item in finnhub_news[:n]:
            score = _score_headline(item.get("headline", ""))
            c = "bull" if score > 0 else ("bear" if score < 0 else "neutral")
            sym = "▲" if score > 0 else ("▼" if score < 0 else "—"
                                          )
            table.add_row(
                _fmt_date(item.get("datetime", "")),
                item.get("source", "")[:14],
                item.get("headline", "")[:60],
                f"[{c}]{sym}[/{c}]",
            )
        console.print(table)
        return

    try:
        items = yf.Ticker(ticker).news
        if not items:
            console.print(f"[muted]Aucune news disponible pour {ticker}")
            return
        table = Table(title=f"[bold]News {ticker}[/bold] — Yahoo Finance", border_style="dim", show_lines=True)
        table.add_column("Date", style="muted", width=17)
        table.add_column("Source", width=16)
        table.add_column("Titre", width=65)
        table.add_column("Sent.", justify="center", width=6)
        for item in items[:n]:
            ct = item.get("content", {})
            title = ct.get("title", item.get("title", ""))
            ts = ct.get("pubDate", "")
            provider = ct.get("provider", {}).get("displayName", "") if isinstance(ct.get("provider"), dict) else ""
            score = _score_headline(title)
            c = "bull" if score > 0 else ("bear" if score < 0 else "neutral")
            sym = "▲" if score > 0 else ("▼" if score < 0 else "—")
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00")).strftime("%Y-%m-%d %H:%M") if ts else ""
            except Exception:
                dt = ts[:16] if ts else ""
            table.add_row(dt, provider[:16], title[:65], f"[{c}]{sym}[/{c}]")
        console.print(table)
        console.print("[muted]Configurez FINNHUB_API_KEY pour plus de news — tapez setup[/muted]")
    except Exception as e:
        console.print(f"[red]Erreur: {e}")


def cmd_sentiment(args: str):
    parts = args.strip().upper().split()
    if not parts:
        console.print("[red]Usage: sentiment <TICKER>")
        return
    ticker = parts[0]

    key = config.get("FINNHUB_API_KEY")
    if key:
        try:
            import finnhub
            client = finnhub.Client(api_key=key)
            data = client.news_sentiment(ticker)
            buzz = data.get("buzz", {})
            sent = data.get("sentiment", {})
            score = sent.get("bearishPercent", 0)
            bull_pct = sent.get("bullishPercent", 0) * 100
            bear_pct = sent.get("bearishPercent", 0) * 100
            articles = buzz.get("articlesInLastWeek", 0)
            weekly_avg = buzz.get("weeklyAverage", 0)
            buzz_score = buzz.get("buzz", 1)

            overall = "BULLISH" if bull_pct > 55 else ("BEARISH" if bear_pct > 55 else "NEUTRE")
            c = "bull" if overall == "BULLISH" else ("bear" if overall == "BEARISH" else "neutral")

            table = Table(show_header=False, border_style="dim", width=45)
            table.add_column("", style="bold cyan", width=22)
            table.add_column("")
            table.add_row("Ticker", f"[bold]{ticker}[/bold]")
            table.add_row("Signal", f"[{c}]{overall}[/{c}]")
            table.add_row("Bullish", f"[bull]{bull_pct:.1f}%[/bull]")
            table.add_row("Bearish", f"[bear]{bear_pct:.1f}%[/bear]")
            table.add_row("Articles (7j)", str(articles))
            table.add_row("Moy. hebdo", f"{weekly_avg:.0f}")
            table.add_row("Buzz score", f"{buzz_score:.2f}x")
            console.print(Panel(table, title=f"Sentiment Finnhub — {ticker}", border_style="cyan"))
            return
        except Exception:
            pass

    try:
        items = yf.Ticker(ticker).news
        if not items:
            console.print(f"[muted]Aucune news pour {ticker}")
            return
        scores = []
        for item in items[:20]:
            ct = item.get("content", {})
            title = ct.get("title", item.get("title", ""))
            scores.append(_score_headline(title))

        avg = sum(scores) / len(scores) if scores else 0
        pos_count = sum(1 for s in scores if s > 0)
        neg_count = sum(1 for s in scores if s < 0)
        overall = "BULLISH" if avg > 0.1 else ("BEARISH" if avg < -0.1 else "NEUTRE")
        c = "bull" if overall == "BULLISH" else ("bear" if overall == "BEARISH" else "neutral")

        table = Table(show_header=False, border_style="dim", width=45)
        table.add_column("", style="bold cyan", width=22)
        table.add_column("")
        table.add_row("Ticker", f"[bold]{ticker}[/bold]")
        table.add_row("Signal", f"[{c}]{overall}[/{c}]")
        table.add_row("Score moyen", f"{avg:+.3f}")
        table.add_row("News positives", f"[bull]{pos_count}[/bull]")
        table.add_row("News négatives", f"[bear]{neg_count}[/bear]")
        table.add_row("Neutres", str(len(scores) - pos_count - neg_count))
        table.add_row("Sources", "Yahoo Finance (keywords)")
        console.print(Panel(table, title=f"Sentiment — {ticker}", border_style="cyan"))
        console.print("[muted]Configurez FINNHUB_API_KEY pour un sentiment professionnel — tapez setup[/muted]")
    except Exception as e:
        console.print(f"[red]Erreur: {e}")
