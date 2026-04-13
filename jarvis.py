import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from core.repl import JarvisREPL
from core.display import console
from rich.panel import Panel
from rich.columns import Columns
from rich.text import Text


def _banner():
    lines = [
        Text("JARVIS TRADING CLI", style="bold cyan", justify="center"),
        Text("Expert Trading Assistant", style="dim", justify="center"),
        Text(""),
        Text("yfinance · pandas-ta · Rich · Fernet", style="dim italic", justify="center"),
        Text(""),
        Text("Tapez  help  pour la liste des commandes", style="bold white", justify="center"),
        Text("       setup pour configurer vos clés API", style="dim white", justify="center"),
    ]
    text = Text("\n").join(lines)
    console.print(Panel(text, border_style="cyan", expand=False, padding=(1, 4)))


def main():
    _banner()
    repl = JarvisREPL()
    try:
        repl.cmdloop()
    except KeyboardInterrupt:
        console.print("\n[dim]Au revoir.[/dim]")


if __name__ == "__main__":
    main()
