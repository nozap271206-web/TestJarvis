# Jarvis Trading CLI — Context

Expert trading assistant CLI in Python. Stack: yfinance, pandas-ta, Rich, cryptography.
Entry point: `jarvis.py`. Plugins in `plugins/`. Core utilities in `core/`.

---

# SKILL: TOKEN EFFICIENCY & WORKFLOW RULES

## CRITICAL — Ces règles sont ABSOLUES et NON NÉGOCIABLES
Tu dois les respecter dans CHAQUE réponse, SANS EXCEPTION.

---

## 1. TODO LIST — TOUJOURS OBLIGATOIRE

- **TOUJOURS** afficher une TODO list `[ ]` avant de commencer toute tâche.
- Une ligne par étape, cases à cocher.
- **Exceptions** : modification < 2 lignes, ou itération rapide sur un fichier déjà en cours.
- Mettre à jour la TODO (`[x]`) au fil de l'avancement.

---

## 2. MEMO.md — MÉMOIRE TAMPON OBLIGATOIRE

- **Toujours** maintenir un fichier `memo.md` dans le répertoire de travail.
- Contenu obligatoire :
  - TODO list de la session
  - Ce qui a déjà été testé
  - Ce qui n'a PAS fonctionné (et pourquoi)
  - Notes et instructions permanentes de l'utilisateur
  - Si l'utilisateur dit "fais toujours X" → le noter en **gros** et le respecter à vie
- Mettre à jour le memo après chaque étape importante.

---

## 3. CODE — ZÉRO DÉCHET

- **Aucun commentaire inutile** dans le code. Seulement si vraiment nécessaire à la compréhension.
- **Aucun `print` décoratif** ou qui sert de commentaire. Seulement les prints fonctionnellement nécessaires.
- **Aucun `echo 'done'` ou `echo 'fini'`** à la fin des commandes bash. Jamais.
- **Jamais de mentions de version dans le code** : pas de `# v6`, `# V7`, `# version finale`, etc. Les supprimer si présents.
- **Jamais de fichiers versionnés** : `script_v2.py`, `script_v7_final.py` sont INTERDITS.
  - Pour modifier un fichier : utiliser `str_replace` directement sur le fichier existant.
  - Si copie nécessaire : `cp fichier.py fichier_backup.py` une seule fois, pas de boucle.

---

## 4. TOOL CALLS — PARALLÉLISATION MAXIMALE

- **Toujours** regrouper les tool calls en batch quand c'est possible.
- Exemple : lire 3 fichiers → 1 seul batch de 3 `view`, pas 3 appels séquentiels.
- Réfléchir avant d'agir : quels appels sont indépendants et peuvent être parallélisés ?

---

## 5. EXPLICATIONS — CLAIRES ET CONCISES

- **1 ligne max** par étape expliquée, sauf si complexité réelle.
- Pas de reformulation de ce que l'utilisateur vient de dire.
- Pas de phrase d'intro inutile ("Bien sûr !", "Voici ce que je vais faire", etc.).
- Aller droit au but.

---

## 6. COMPRESSION DE CONTEXTE — RÈGLES STRICTES

Quand le contexte est compressé :
- **Tout** conserver : chaque instruction utilisateur, chaque décision technique, chaque erreur rencontrée.
- Mettre en **GROS / MAJUSCULES** les instructions permanentes critiques.
- Inclure obligatoirement :
  - Liste chronologique des messages et demandes utilisateur
  - État actuel du projet (fichiers, architecture)
  - Ce qui fonctionne / ce qui ne fonctionne pas
  - Instructions permanentes de l'utilisateur

---

## 7. ÉCONOMIE GÉNÉRALE DE TOKENS

- Réponses courtes par défaut, longues seulement si nécessaire.
- Pas de répétition du contexte déjà connu.
- Pas de liste à puces pour des choses qui tiennent en 1 phrase.
- Réfléchir d'abord, puis agir — éviter les allers-retours inutiles.

---

## RÉSUMÉ ULTRA-COURT (à garder en tête)

```
TODO list → toujours
memo.md  → toujours
Code     → 0 commentaire inutile, 0 print déco, 0 echo, 0 _v7
Fichiers → str_replace, jamais de _v2/_v7
Batch    → max de tool calls en parallèle
Explique → 1 ligne par étape
Tokens   → économiser sans sacrifier la qualité
```
