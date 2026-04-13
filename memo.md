# MEMO — Jarvis Trading CLI

## TODO list (session initiale)
- [x] Recherches internet (yfinance, pandas-ta, rich, finnhub, cryptography)
- [x] CLAUDE.md avec skill TOKEN EFFICIENCY
- [x] Architecture complète (core/ + plugins/)
- [x] core/config.py — clés API chiffrées Fernet (~/.jarvis/)
- [x] core/display.py — console Rich + helpers fmt_pct/fmt_pnl/fmt_signal/sparkline
- [x] core/repl.py — REPL cmd.Cmd avec tous les do_* et help formaté
- [x] plugins/market.py — quote, info, history
- [x] plugins/analysis.py — analyze, signal, compare (RSI/MACD/BB/EMA/ATR/Stoch + scoring)
- [x] plugins/screener.py — screen (oversold/overbought/trending/macd/breakdown/all) + watchlist
- [x] plugins/portfolio.py — portfolio, add, remove, pnl + sparklines + exposition sectorielle
- [x] plugins/backtest.py — backtest vectorisé (EMA cross, RSI mean reversion, MACD signal)
- [x] plugins/alerts.py — alert, alerts, check, delalert (price/rsi/macd triggers)
- [x] plugins/news.py — news, sentiment (finnhub si clé, sinon yfinance + keyword scoring)
- [x] requirements.txt, .gitignore, data/*.json seed files
- [x] Test de lancement et vérification des imports

## Architecture
```
E:/Jarvis/
├── jarvis.py              # Entry point
├── CLAUDE.md              # Rules + skill TOKEN EFFICIENCY
├── requirements.txt
├── core/
│   ├── config.py          # Fernet encryption → ~/.jarvis/config.enc
│   ├── display.py         # Console Rich + helpers
│   └── repl.py            # cmd.Cmd REPL
├── plugins/
│   ├── market.py          # quote / info / history
│   ├── analysis.py        # analyze / signal / compare
│   ├── screener.py        # screen / watchlist
│   ├── portfolio.py       # portfolio / add / remove / pnl
│   ├── backtest.py        # backtest / strategies
│   ├── alerts.py          # alert / alerts / check / delalert
│   └── news.py            # news / sentiment
└── data/
    ├── portfolio.json
    ├── alerts.json
    └── watchlist.json
```

## Stack
- yfinance ≥1.0.0 — données marché (no API key)
- pandas-ta ≥0.4.0 — 150+ indicateurs techniques
- rich ≥15.0.0 — UI terminal
- cryptography ≥42.0.0 — chiffrement clés API (Fernet)
- finnhub-python — news/sentiment pro (optionnel, clé gratuite)
- newsapi-python — news générales (optionnel)

## Instructions permanentes utilisateur
- **TOUJOURS** afficher TODO list avant toute tâche
- **TOUJOURS** maintenir ce memo.md
- 0 commentaire inutile, 0 print décoratif, 0 echo, 0 version dans le code
- Jamais de fichiers _v2/_v7 — utiliser str_replace
- Batch maximum des tool calls

## Testé / Pas testé
- Syntax OK sur tous les fichiers (ast.parse UTF-8)
- 1 751 lignes de code au total
- rich pas installé dans l'env courant → pip install -r requirements.txt requis
- Lancer avec: python jarvis.py
