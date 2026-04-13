import math
import yfinance as yf
import pandas as pd
import ta
from rich.table import Table
from core.display import console

STRATEGIES = {
    "ema":  "EMA Crossover (EMA20/EMA50) — long quand EMA rapide > EMA lente",
    "rsi":  "RSI Mean Reversion — achat RSI<30, vente RSI>70",
    "macd": "MACD Signal Cross — long quand MACD > Signal",
    "all":  "Lancer les 3 stratégies",
}


def _safe(v):
    if v is None:
        return None
    try:
        f = float(v)
        return None if math.isnan(f) or math.isinf(f) else f
    except (TypeError, ValueError):
        return None


def _metrics(d: pd.DataFrame, strat_name: str, bh_ret: float) -> dict:
    d = d.dropna(subset=["strat_ret"])
    if d.empty:
        return {}
    total = float((1 + d["strat_ret"]).prod() - 1)
    std = float(d["strat_ret"].std())
    sharpe = float(d["strat_ret"].mean() / std * (252 ** 0.5)) if std > 0 else 0.0
    cum = (1 + d["strat_ret"]).cumprod()
    max_dd = float(((cum - cum.cummax()) / cum.cummax()).min())
    n_trades = int(d["pos"].diff().abs().sum() / 2)
    in_pos = d.loc[d["pos"].shift(1) == 1, "strat_ret"]
    win_rate = float((in_pos > 0).sum() / len(in_pos)) if len(in_pos) > 0 else 0.0
    return {"strategy": strat_name, "total_return": total, "buy_hold_return": bh_ret,
            "sharpe": sharpe, "max_drawdown": max_dd, "n_trades": n_trades, "win_rate": win_rate}


def _run_ema(df: pd.DataFrame, bh: float) -> dict:
    d = df.copy()
    d["ema_f"] = ta.trend.EMAIndicator(d["Close"], window=20).ema_indicator()
    d["ema_s"] = ta.trend.EMAIndicator(d["Close"], window=50).ema_indicator()
    d.dropna(inplace=True)
    d["pos"] = (d["ema_f"] > d["ema_s"]).astype(int)
    d["daily_ret"] = d["Close"].pct_change()
    d["strat_ret"] = d["pos"].shift(1) * d["daily_ret"]
    return _metrics(d, "EMA Cross (20/50)", bh)


def _run_rsi(df: pd.DataFrame, bh: float) -> dict:
    d = df.copy()
    d["rsi"] = ta.momentum.RSIIndicator(d["Close"], window=14).rsi()
    d.dropna(inplace=True)
    pos, in_pos = [], False
    for v in d["rsi"]:
        sv = _safe(v)
        if sv is None:
            pos.append(0); continue
        if not in_pos and sv < 30:
            in_pos = True
        elif in_pos and sv > 70:
            in_pos = False
        pos.append(1 if in_pos else 0)
    d["pos"] = pos
    d["daily_ret"] = d["Close"].pct_change()
    d["strat_ret"] = d["pos"].shift(1) * d["daily_ret"]
    return _metrics(d, "RSI (30/70)", bh)


def _run_macd(df: pd.DataFrame, bh: float) -> dict:
    d = df.copy()
    macd_ind = ta.trend.MACD(d["Close"])
    d["macd"] = macd_ind.macd()
    d["macd_sig"] = macd_ind.macd_signal()
    d.dropna(inplace=True)
    d["pos"] = (d["macd"] > d["macd_sig"]).astype(int)
    d["daily_ret"] = d["Close"].pct_change()
    d["strat_ret"] = d["pos"].shift(1) * d["daily_ret"]
    return _metrics(d, "MACD Signal", bh)


def cmd_backtest(args: str):
    parts = args.strip().split()
    if not parts:
        console.print("[red]Usage: backtest <TICKER> [period: 1y|2y|5y] [strategy: ema|rsi|macd|all]")
        return
    ticker = parts[0].upper()
    period, strategy = "2y", "all"
    for p in parts[1:]:
        if p in {"1y", "2y", "3y", "5y"}:
            period = p
        elif p in STRATEGIES:
            strategy = p

    with console.status(f"Téléchargement {ticker} ({period})..."):
        df = yf.Ticker(ticker).history(period=period)

    if df.empty or len(df) < 60:
        console.print(f"[red]Données insuffisantes ({len(df)} jours)")
        return

    bh = float(df["Close"].iloc[-1] / df["Close"].iloc[0] - 1)
    strats = {"ema", "rsi", "macd"} if strategy == "all" else {strategy}

    with console.status("Calcul..."):
        results = []
        if "ema" in strats:  results.append(_run_ema(df, bh))
        if "rsi" in strats:  results.append(_run_rsi(df, bh))
        if "macd" in strats: results.append(_run_macd(df, bh))

    table = Table(title=f"[bold]Backtest {ticker}[/bold] — {period}", border_style="dim", header_style="bold cyan")
    table.add_column("Stratégie", width=22)
    table.add_column("Rendement", justify="right", width=12)
    table.add_column("Buy & Hold", justify="right", width=12)
    table.add_column("Sharpe", justify="right", width=8)
    table.add_column("Max DD", justify="right", width=10)
    table.add_column("Trades", justify="right", width=8)
    table.add_column("Win Rate", justify="right", width=10)

    for r in [x for x in results if x]:
        tr, bhr = r["total_return"], r["buy_hold_return"]
        c_tr = "green" if tr > 0 else "red"
        c_bh = "green" if bhr > 0 else "red"
        wc = "green" if r["win_rate"] > 0.5 else "red"
        table.add_row(
            r["strategy"],
            f"[{c_tr}]{'+' if tr>0 else ''}{tr*100:.1f}%[/{c_tr}]",
            f"[{c_bh}]{'+' if bhr>0 else ''}{bhr*100:.1f}%[/{c_bh}]",
            f"{r['sharpe']:.2f}",
            f"[red]{r['max_drawdown']*100:.1f}%[/red]",
            str(r["n_trades"]),
            f"[{wc}]{r['win_rate']*100:.1f}%[/{wc}]",
        )
    console.print(table)
    console.print("[muted]Performances passées ≠ performances futures. Backtest sans frais ni slippage.[/muted]")


def cmd_strategies(args: str):
    table = Table(title="Stratégies disponibles", border_style="dim", show_header=False)
    table.add_column("", style="bold cyan", width=10)
    table.add_column("")
    for k, v in STRATEGIES.items():
        if k != "all":
            table.add_row(k, v)
    console.print(table)
