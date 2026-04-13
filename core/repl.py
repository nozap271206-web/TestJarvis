import cmd
import os
from core.display import console
from rich.table import Table
from rich.panel import Panel
from plugins import market, analysis, screener, portfolio, backtest, alerts, news, broker
import core.config as config

_HELP = {
    "Market Data": [
        ("quote <TICKER...>",                  "Prix temps réel — ex: quote AAPL MSFT BTC-USD"),
        ("info <TICKER>",                      "Fiche société (sector, P/E, market cap, beta...)"),
        ("history <TICKER> [period]",          "Historique OHLCV — periods: 1d 5d 1mo 3mo 6mo 1y 2y 5y"),
    ],
    "Analyse Technique": [
        ("analyze <TICKER> [period]",          "Analyse complète (RSI, MACD, Bollinger, EMA, ATR, Stoch)"),
        ("signal <TICKER...>",                 "Signal BUY/SELL/NEUTRAL avec score pour un ou plusieurs actifs"),
        ("compare <T1> <T2> [period]",         "Comparaison côte-à-côte de deux actifs"),
    ],
    "Screener": [
        ("screen [filtre]",                    "Filtres: oversold | overbought | trending | macd | breakdown | all"),
        ("watchlist [list|add|remove|reset]",  "Gérer la liste d'actifs du screener"),
    ],
    "Portfolio": [
        ("portfolio",                          "Voir positions avec P&L en temps réel + sparklines"),
        ("add <TICKER> <QTY> <PRIX>",          "Ajouter / renforcer une position (calcule PRU pondéré)"),
        ("remove <TICKER>",                    "Supprimer une position"),
        ("pnl",                               "P&L détaillé + exposition sectorielle"),
    ],
    "Backtesting": [
        ("backtest <TICKER> [period] [strat]", "Backtest vectorisé — strat: ema | rsi | macd | all"),
        ("strategies",                         "Lister les stratégies disponibles"),
    ],
    "Alertes": [
        ("alert <TICKER> <TYPE> [VAL]",        "Types: price_above|price_below|rsi_above|rsi_below|macd_bull|macd_bear"),
        ("alerts",                             "Voir alertes actives"),
        ("check",                              "Vérifier et déclencher les alertes"),
        ("delalert <ID>",                      "Supprimer une alerte"),
    ],
    "News & Sentiment": [
        ("news <TICKER> [n]",                  "Dernières news avec sentiment (n = nb articles, défaut 5)"),
        ("sentiment <TICKER>",                 "Score sentiment — Finnhub si clé dispo, sinon keywords"),
    ],
    "Broker & Trading": [
        ("connect [paper|mt5|alpaca]",                  "Connecter un broker (paper = simulation gratuite)"),
        ("account",                                      "Infos compte: balance, équité, marge libre"),
        ("positions",                                    "Positions ouvertes avec P&L flottant"),
        ("orders",                                       "Ordres en attente"),
        ("trade <SYM> <buy|sell> <vol> [entry=X] [sl=X] [tp=X,Y,Z]", "Passer un ordre (multi-TP possible)"),
        ("close <TICKET|all|SYMBOL>",                    "Clôturer position(s)"),
        ("modify <TICKET> [sl=X] [tp=X]",               "Modifier SL/TP d'une position"),
        ("tradehistory [n]",                             "Historique des trades (défaut 20)"),
        ("auto <SYM> [vol] [interval_min=15]",           "Lancer l'auto trading sur un symbole"),
        ("autooff [SYMBOL]",                             "Arrêter l'auto trading"),
        ("autostatus",                                   "Voir les jobs auto trading actifs"),
        ("disconnect",                                   "Déconnecter le broker"),
    ],
    "Configuration": [
        ("setup",                              "Guide de configuration des clés API"),
        ("config [list|set KEY VAL|delete K]", "Gérer les clés API chiffrées"),
        ("clear",                              "Vider le terminal"),
    ],
}


class JarvisREPL(cmd.Cmd):
    prompt = "\n[Jarvis] > "
    intro = ""

    def do_quote(self, args):      market.cmd_quote(args)
    def do_info(self, args):       market.cmd_info(args)
    def do_history(self, args):    market.cmd_history(args)

    def do_analyze(self, args):    analysis.cmd_analyze(args)
    def do_signal(self, args):     analysis.cmd_signal(args)
    def do_compare(self, args):    analysis.cmd_compare(args)

    def do_screen(self, args):     screener.cmd_screen(args)
    def do_watchlist(self, args):  screener.cmd_watchlist(args)

    def do_portfolio(self, args):  portfolio.cmd_portfolio(args)
    def do_add(self, args):        portfolio.cmd_add(args)
    def do_remove(self, args):     portfolio.cmd_remove(args)
    def do_pnl(self, args):        portfolio.cmd_pnl(args)

    def do_backtest(self, args):   backtest.cmd_backtest(args)
    def do_strategies(self, args): backtest.cmd_strategies(args)

    def do_alert(self, args):      alerts.cmd_alert(args)
    def do_alerts(self, args):     alerts.cmd_alerts(args)
    def do_check(self, args):      alerts.cmd_check(args)
    def do_delalert(self, args):   alerts.cmd_delalert(args)

    def do_news(self, args):         news.cmd_news(args)
    def do_sentiment(self, args):    news.cmd_sentiment(args)

    def do_connect(self, args):      broker.cmd_connect(args)
    def do_disconnect(self, args):   broker.cmd_disconnect(args)
    def do_account(self, args):      broker.cmd_account(args)
    def do_positions(self, args):    broker.cmd_positions(args)
    def do_orders(self, args):       broker.cmd_orders(args)
    def do_trade(self, args):        broker.cmd_trade(args)
    def do_close(self, args):        broker.cmd_close(args)
    def do_modify(self, args):       broker.cmd_modify(args)
    def do_tradehistory(self, args): broker.cmd_history(args)
    def do_auto(self, args):         broker.cmd_auto(args)
    def do_autooff(self, args):      broker.cmd_autooff(args)
    def do_autostatus(self, args):   broker.cmd_autostatus(args)

    def do_setup(self, args):      _cmd_setup()
    def do_config(self, args):     _cmd_config(args)
    def do_clear(self, args):      os.system("cls" if os.name == "nt" else "clear")
    def do_quit(self, args):       return True
    def do_exit(self, args):       return True
    def do_EOF(self, args):        console.print(); return True

    def default(self, line):
        console.print(f"[red]Inconnue: '{line.split()[0]}'[/red] — tapez [bold]help[/bold]")

    def do_help(self, args):
        if args.strip():
            arg = args.strip().split()[0]
            for cmds in _HELP.values():
                for name, desc in cmds:
                    if name.split()[0] == arg:
                        console.print(Panel(f"[bold cyan]{name}[/bold cyan]\n{desc}", border_style="cyan", expand=False))
                        return
            console.print(f"[red]Commande inconnue: {arg}")
            return

        for category, cmds in _HELP.items():
            table = Table(show_header=False, border_style="dim", padding=(0, 1))
            table.add_column("", style="bold cyan", width=40)
            table.add_column("")
            for name, desc in cmds:
                table.add_row(name, desc)
            console.print(Panel(table, title=f"[bold]{category}[/bold]", border_style="dim"))

    def emptyline(self):
        pass


def _cmd_setup():
    keys = [
        ("FINNHUB_API_KEY",  "News pro + sentiment + données fondamentales", "https://finnhub.io"),
        ("NEWS_API_KEY",     "NewsAPI — news généralistes",                  "https://newsapi.org"),
    ]
    table = Table(show_header=False, border_style="dim")
    table.add_column("Clé", style="bold cyan", width=20)
    table.add_column("Statut", width=16)
    table.add_column("Description")
    for key, desc, url in keys:
        current = config.get(key)
        status = "[green]✓ configurée[/green]" if current else "[muted]non configurée[/muted]"
        table.add_row(key, status, f"{desc}\n[dim]{url}[/dim]")
    console.print(Panel(table, title="Configuration API", border_style="cyan"))
    console.print("\n  Pour ajouter une clé: [bold cyan]config set FINNHUB_API_KEY votre_clé[/bold cyan]")
    console.print("  Les clés sont chiffrées localement dans ~/.jarvis/config.enc")


def _cmd_config(args: str):
    parts = args.strip().split(None, 2)
    if not parts or parts[0] == "list":
        keys = config.list_keys()
        if not keys:
            console.print("[muted]Aucune clé. Tapez [bold]setup[/bold]")
            return
        table = Table(border_style="dim", header_style="bold")
        table.add_column("Clé", style="bold cyan")
        table.add_column("Statut")
        for k in keys:
            table.add_row(k, "[green]✓ configurée[/green]")
        console.print(table)
    elif parts[0] == "set" and len(parts) == 3:
        config.set_key(parts[1], parts[2])
        console.print(f"[green]✓ {parts[1]} sauvegardée (chiffrée)")
    elif parts[0] == "delete" and len(parts) == 2:
        config.delete(parts[1])
        console.print(f"[yellow]✓ {parts[1]} supprimée")
    else:
        console.print("[red]Usage: config [list | set <KEY> <VALUE> | delete <KEY>]")
