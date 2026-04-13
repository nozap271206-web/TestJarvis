import math
import yfinance as yf
import ta
from rich.table import Table
from rich.panel import Panel
from core.display import console, fmt_signal, fmt_rsi


def _safe(v) -> float | None:
    if v is None:
        return None
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _compute(ticker: str, period: str = "1y") -> dict | None:
    df = yf.Ticker(ticker).history(period=period)
    if df.empty or len(df) < 20:
        return None
    c, h, lo = df["Close"], df["High"], df["Low"]

    rsi_val    = _safe(ta.momentum.RSIIndicator(c, window=14).rsi().iloc[-1])
    macd_ind   = ta.trend.MACD(c)
    macd_val   = _safe(macd_ind.macd().iloc[-1])
    macd_sig   = _safe(macd_ind.macd_signal().iloc[-1])
    macd_hist  = _safe(macd_ind.macd_diff().iloc[-1])
    bb         = ta.volatility.BollingerBands(c, window=20)
    bb_lower   = _safe(bb.bollinger_lband().iloc[-1])
    bb_upper   = _safe(bb.bollinger_uband().iloc[-1])
    bb_pct     = _safe(bb.bollinger_pband().iloc[-1])
    ema20      = _safe(ta.trend.EMAIndicator(c, window=20).ema_indicator().iloc[-1])
    ema50      = _safe(ta.trend.EMAIndicator(c, window=50).ema_indicator().iloc[-1])
    ema200     = _safe(ta.trend.EMAIndicator(c, window=200).ema_indicator().iloc[-1]) if len(df) >= 200 else None
    atr        = _safe(ta.volatility.AverageTrueRange(h, lo, c, window=14).average_true_range().iloc[-1])
    stoch      = ta.momentum.StochasticOscillator(h, lo, c)
    stoch_k    = _safe(stoch.stoch().iloc[-1])
    stoch_d    = _safe(stoch.stoch_signal().iloc[-1])

    return {
        "price": _safe(c.iloc[-1]),
        "rsi": rsi_val, "macd": macd_val, "macd_sig": macd_sig, "macd_hist": macd_hist,
        "bb_lower": bb_lower, "bb_upper": bb_upper, "bb_pct": bb_pct,
        "ema20": ema20, "ema50": ema50, "ema200": ema200,
        "atr": atr, "stoch_k": stoch_k, "stoch_d": stoch_d,
        "df": df,
    }


def _score(ind: dict) -> tuple:
    score = 0
    reasons = []
    p = ind["price"]

    rsi = ind.get("rsi")
    if rsi is not None:
        if rsi < 30:
            score += 2; reasons.append(f"RSI {rsi:.1f} — survendu [bull]▲▲[/bull]")
        elif rsi < 45:
            score += 1; reasons.append(f"RSI {rsi:.1f} — zone basse [bull]▲[/bull]")
        elif rsi > 70:
            score -= 2; reasons.append(f"RSI {rsi:.1f} — suracheté [bear]▼▼[/bear]")
        elif rsi > 55:
            score -= 1; reasons.append(f"RSI {rsi:.1f} — zone haute [bear]▼[/bear]")
        else:
            reasons.append(f"RSI {rsi:.1f} — neutre")

    macd, msig = ind.get("macd"), ind.get("macd_sig")
    if macd is not None and msig is not None:
        if macd > msig:
            score += 1; reasons.append(f"MACD {macd:.3f} > Signal {msig:.3f} [bull]▲[/bull]")
        else:
            score -= 1; reasons.append(f"MACD {macd:.3f} < Signal {msig:.3f} [bear]▼[/bear]")

    ema50 = ind.get("ema50")
    if p and ema50:
        if p > ema50:
            score += 1; reasons.append(f"Prix > EMA50 ({ema50:.2f}) [bull]▲[/bull]")
        else:
            score -= 1; reasons.append(f"Prix < EMA50 ({ema50:.2f}) [bear]▼[/bear]")

    ema200 = ind.get("ema200")
    if p and ema200:
        if p > ema200:
            score += 1; reasons.append(f"Prix > EMA200 ({ema200:.2f}) — bull market [bull]▲[/bull]")
        else:
            score -= 1; reasons.append(f"Prix < EMA200 ({ema200:.2f}) — bear market [bear]▼[/bear]")

    bp = ind.get("bb_pct")
    if bp is not None:
        if bp < 0.2:
            score += 1; reasons.append(f"BB%B {bp:.2f} — près bande basse [bull]▲[/bull]")
        elif bp > 0.8:
            score -= 1; reasons.append(f"BB%B {bp:.2f} — près bande haute [bear]▼[/bear]")

    sk = ind.get("stoch_k")
    if sk is not None:
        if sk < 20:
            score += 1; reasons.append(f"Stoch K {sk:.1f} — survendu [bull]▲[/bull]")
        elif sk > 80:
            score -= 1; reasons.append(f"Stoch K {sk:.1f} — suracheté [bear]▼[/bear]")

    signal = (
        "STRONG BUY"  if score >= 4 else
        "BUY"         if score >= 2 else
        "STRONG SELL" if score <= -4 else
        "SELL"        if score <= -2 else
        "NEUTRAL"
    )
    return signal, score, reasons


def cmd_analyze(args: str):
    parts = args.strip().upper().split()
    if not parts:
        console.print("[red]Usage: analyze <TICKER> [period: 6mo|1y|2y]")
        return
    ticker = parts[0]
    period = parts[1] if len(parts) > 1 else "1y"

    with console.status(f"Analyse de {ticker}..."):
        ind = _compute(ticker, period)

    if ind is None:
        console.print(f"[red]Données insuffisantes pour {ticker}")
        return

    signal, score, reasons = _score(ind)
    p = ind["price"]

    header = Table.grid(padding=1)
    header.add_column()
    header.add_row(f"Prix actuel: [bold cyan]${p:.2f}[/bold cyan]")
    header.add_row(f"Signal:      {fmt_signal(signal)}  (score: {score:+d})")
    console.print(Panel(header, title=f"[bold]{ticker}[/bold] — Analyse Technique", border_style="cyan"))

    table = Table(border_style="dim", header_style="bold")
    table.add_column("Indicateur", width=20)
    table.add_column("Valeur", justify="right", width=14)
    table.add_column("Interprétation", width=45)

    rsi = ind.get("rsi")
    table.add_row("RSI (14)", fmt_rsi(rsi) if rsi else "[muted]N/A[/muted]",
                  "[bull]Survendu[/bull]" if rsi and rsi < 30 else
                  "[bear]Suracheté[/bear]" if rsi and rsi > 70 else "Neutre")

    macd, msig, mhist = ind.get("macd"), ind.get("macd_sig"), ind.get("macd_hist")
    if macd and msig:
        c = "bull" if macd > msig else "bear"
        table.add_row("MACD (12/26/9)", f"[{c}]{macd:.4f}[/{c}]",
                      f"Signal: {msig:.4f} | Hist: {mhist:.4f}" if mhist else f"Signal: {msig:.4f}")

    for label, key in [("EMA 20", "ema20"), ("EMA 50", "ema50"), ("EMA 200", "ema200")]:
        v = ind.get(key)
        if v and p:
            c = "bull" if p > v else "bear"
            diff = (p - v) / v * 100
            sign = "+" if diff >= 0 else ""
            table.add_row(label, f"${v:.2f}", f"Prix [{c}]{sign}{diff:.1f}%[/{c}] vs MA")

    bb_l, bb_u, bb_p = ind.get("bb_lower"), ind.get("bb_upper"), ind.get("bb_pct")
    if bb_l and bb_u:
        table.add_row("Bollinger (20)", f"${bb_l:.2f}–${bb_u:.2f}",
                      f"BB%B: {bb_p:.2f}" if bb_p is not None else "")

    atr = ind.get("atr")
    if atr and p:
        atr_pct = atr / p * 100
        vola = "[bear]ÉLEVÉE[/bear]" if atr_pct > 3 else "[neutral]NORMALE[/neutral]" if atr_pct > 1.5 else "[bull]FAIBLE[/bull]"
        table.add_row("ATR (14)", f"${atr:.2f}", f"Volatilité {vola} ({atr_pct:.1f}%)")

    sk, sd = ind.get("stoch_k"), ind.get("stoch_d")
    if sk and sd:
        c = "bull" if sk < 20 else ("bear" if sk > 80 else "neutral")
        table.add_row("Stochastique", f"[{c}]K:{sk:.1f} D:{sd:.1f}[/{c}]",
                      "[bull]Survendu[/bull]" if sk < 20 else
                      "[bear]Suracheté[/bear]" if sk > 80 else "Neutre")

    console.print(table)

    reasons_table = Table(show_header=False, border_style="dim", padding=(0, 1))
    reasons_table.add_column("", width=60)
    for r in reasons:
        reasons_table.add_row(r)
    console.print(Panel(reasons_table, title="Facteurs de décision", border_style="dim"))


def cmd_signal(args: str):
    parts = args.strip().upper().split()
    if not parts:
        console.print("[red]Usage: signal <TICKER> [TICKER2 ...]")
        return

    table = Table(title="Signaux de Trading", border_style="dim", header_style="bold cyan")
    table.add_column("Ticker", width=8)
    table.add_column("Prix", justify="right", width=12)
    table.add_column("Signal", width=14)
    table.add_column("Score", justify="center", width=8)
    table.add_column("RSI", justify="right", width=8)
    table.add_column("MACD", justify="right", width=10)
    table.add_column("vs EMA200", justify="right", width=12)

    for ticker in parts:
        with console.status(f"  {ticker}..."):
            ind = _compute(ticker)
        if ind is None:
            table.add_row(ticker, "[red]N/A[/red]", "-", "-", "-", "-", "-")
            continue
        signal, score, _ = _score(ind)
        p = ind["price"]
        rsi = ind.get("rsi")
        macd, msig = ind.get("macd"), ind.get("macd_sig")
        ema200 = ind.get("ema200")
        macd_str = ("[bull]BULL[/bull]" if macd > msig else "[bear]BEAR[/bear]") if macd and msig else "[muted]N/A[/muted]"
        ema_str = (f"[bull]+{(p-ema200)/ema200*100:.1f}%[/bull]" if p > ema200 else f"[bear]{(p-ema200)/ema200*100:.1f}%[/bear]") if ema200 and p else "[muted]N/A[/muted]"
        table.add_row(
            f"[bold]{ticker}[/bold]", f"${p:.2f}", fmt_signal(signal), f"{score:+d}",
            fmt_rsi(rsi) if rsi else "[muted]N/A[/muted]", macd_str, ema_str,
        )
    console.print(table)


def cmd_compare(args: str):
    parts = args.strip().upper().split()
    if len(parts) < 2:
        console.print("[red]Usage: compare <TICKER1> <TICKER2> [period: 6mo|1y|2y]")
        return
    t1, t2 = parts[0], parts[1]
    period = parts[2] if len(parts) > 2 else "1y"

    with console.status(f"Comparaison {t1} vs {t2}..."):
        i1, i2 = _compute(t1, period), _compute(t2, period)

    if i1 is None or i2 is None:
        console.print("[red]Données insuffisantes")
        return

    s1, sc1, _ = _score(i1)
    s2, sc2, _ = _score(i2)
    df1, df2 = i1["df"], i2["df"]
    ret1 = (df1["Close"].iloc[-1] / df1["Close"].iloc[0] - 1) * 100
    ret2 = (df2["Close"].iloc[-1] / df2["Close"].iloc[0] - 1) * 100

    table = Table(title=f"[bold]{t1} vs {t2}[/bold] — {period}", border_style="dim")
    table.add_column("Métrique", style="bold cyan", width=22)
    table.add_column(t1, justify="right", width=18)
    table.add_column(t2, justify="right", width=18)

    def row(label, v1, v2, hib=True):
        c1 = "bull" if (hib and v1 > v2) or (not hib and v1 < v2) else "bear"
        c2 = "bull" if (hib and v2 > v1) or (not hib and v2 < v1) else "bear"
        return label, f"[{c1}]{v1}[/{c1}]", f"[{c2}]{v2}[/{c2}]"

    table.add_row("Prix actuel", f"${i1['price']:.2f}", f"${i2['price']:.2f}")
    table.add_row(*row(f"Rendement {period}", f"{ret1:+.1f}%", f"{ret2:+.1f}%"))
    table.add_row("Signal", fmt_signal(s1), fmt_signal(s2))
    table.add_row(*row("Score", f"{sc1:+d}", f"{sc2:+d}"))
    if i1.get("rsi") and i2.get("rsi"):
        table.add_row("RSI (14)", f"{i1['rsi']:.1f}", f"{i2['rsi']:.1f}")
    if i1.get("atr") and i2.get("atr") and i1["price"] and i2["price"]:
        v1 = i1["atr"] / i1["price"] * 100
        v2 = i2["atr"] / i2["price"] * 100
        table.add_row(*row("Volatilité (ATR%)", f"{v1:.2f}%", f"{v2:.2f}%", hib=False))
    console.print(table)
