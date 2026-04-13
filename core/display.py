from rich.console import Console
from rich.theme import Theme

theme = Theme({
    "bull": "bold green",
    "bear": "bold red",
    "neutral": "bold yellow",
    "info": "bold cyan",
    "muted": "dim white",
})

console = Console(theme=theme)


def fmt_pct(v: float) -> str:
    sign = "+" if v > 0 else ""
    c = "bull" if v > 0 else ("bear" if v < 0 else "neutral")
    return f"[{c}]{sign}{v:.2f}%[/{c}]"


def fmt_pnl(v: float) -> str:
    sign = "+" if v >= 0 else ""
    c = "bull" if v > 0 else ("bear" if v < 0 else "neutral")
    return f"[{c}]{sign}${v:,.2f}[/{c}]"


def fmt_signal(signal: str) -> str:
    colors = {
        "STRONG BUY": "bold green",
        "BUY": "green",
        "NEUTRAL": "yellow",
        "SELL": "red",
        "STRONG SELL": "bold red",
    }
    c = colors.get(signal, "white")
    return f"[{c}]{signal}[/{c}]"


def fmt_rsi(v: float) -> str:
    if v < 30:
        return f"[bull]{v:.1f}[/bull]"
    if v > 70:
        return f"[bear]{v:.1f}[/bear]"
    return f"[neutral]{v:.1f}[/neutral]"


def sparkline(prices: list, width: int = 10) -> str:
    if not prices or len(prices) < 2:
        return "─" * width
    mn, mx = min(prices), max(prices)
    if mn == mx:
        return "─" * width
    chars = "▁▂▃▄▅▆▇█"
    step = max(1, len(prices) // width)
    sampled = prices[::step][:width]
    while len(sampled) < width:
        sampled.append(sampled[-1])
    return "".join(chars[min(int((p - mn) / (mx - mn) * 7), 7)] for p in sampled)
