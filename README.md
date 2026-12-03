# Primebet AI Analytics

Projet **DME Systems** pour **Primebet Zimbabwe** (`primebet.co.zw`, devise `USD`) : segmentation joueurs, détection du risque de churn, veille marché en direct (Scrapy) et recommandations marketing par IA, présentés via un dashboard Streamlit.

## État d'avancement
- [x] **Phase 1 — Data Engineering & EDA** : nettoyage de 10 300 profils d'amorçage (38 variables)
- [x] **Phase 2A — Segmentation K-Means** (`src/ml_engine/segmentation.py`) : 4 personas dynamiques (Silhouette `0.1545`)
- [x] **Phase 2B — Scoring de Churn** (`src/ml_engine/churn_model.py`) : `HistGradientBoostingClassifier` sans leakage (ROC-AUC holdout `0.7763`, lift ~8x entre palier Faible et Critique)
- [x] **Phase 3 — Collecte Live (`src/collector/`)** : API JSON Primebet (`Premier League`, `UEFA Champions League`, `Promotions`, `Crash Games` en USD) avec écriture atomique, `cached_fallback` et planificateur automatique en tâche de fond (`scheduler.py`)
- [x] **Phase 4 — Agent IA Stratège** (`src/ai_strategist/`) : génération de cahiers des charges marketing via Gemini Flash / Gemini 4 Hydrogène + Pydantic, cache/archivage (`briefs/`) et export PDF exécutif (`ReportLab`)
- [x] **Phase 5 — Dashboard Exécutif Streamlit** (`app.py`, `src/config.py`, `src/dashboard/`) : 8 écrans Brand Edition (`#ffa400` / `#e73f38`), interface bilingue **EN / FR** (`i18n.py`), conformité Jeu Responsable, protection CSV Injection et export PDF
- [ ] **Phase 6 — Production sur vraies données & MLOps mensuel** : adaptateur ETL anonymisé, calibration des probabilités et activation des vues *MLOps* et *Conversion*

## Structure
- `assets/` : logo officiel Primebet utilisé dans le dashboard et les exports PDF
- `data/raw/` : datasets bruts (non suivis par Git)
- `data/processed/` : données nettoyées, profils JSON, contexte live (`primebet_live_context.json`) et cahiers des charges archivés (`briefs/`)
- `models/` : pipelines scikit-learn sérialisés (`.pkl`)
- `src/config.py` : configuration centralisée (marché Zimbabwe, USD, SmilePay, palette marque, lecture `.env` / `st.secrets`)
- `src/collector/` : crawler multi-endpoints (`primebet_crawler`), lanceur isolé (`run_scraper.py` avec mode `--loop`) et planificateur automatique (`scheduler.py`)
- `src/ml_engine/` : segmentation (`segmentation.py`) et scoring churn (`churn_model.py`)
- `src/ai_strategist/` : schémas Pydantic, client multi-modèles Gemini, constructeur de contexte sans PII, stratège & export PDF
- `src/dashboard/` : chargeurs indexés `mtime`, traductions EN/FR (`i18n.py`), styles Brand Edition et vues Streamlit (Écrans 0 à 7)
- `tests/` : 17 tests automatisés hors-ligne (`unittest`)
- `app.py` : point d'entrée du dashboard Streamlit

## Démarrage (Windows PowerShell / Linux)
```bash
python -m venv .venv
# Linux/macOS : source .venv/bin/activate
# Windows PowerShell : .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Lancer la collecte marché en direct (ou en continu toutes les 6h avec --loop)
python -m src.collector.run_scraper
# python -m src.collector.run_scraper --loop --interval-hours 6

# Lancer les tests unitaires
python -m unittest discover -s tests -v

# Lancer le dashboard exécutif Streamlit
streamlit run app.py
```

## Déploiement Streamlit Community Cloud
1. Sélectionner **Python 3.12** dans les paramètres avancés de l'application (point d'entrée `app.py`).
2. Ajouter les secrets dans **App Settings → Secrets** (`secrets.toml`) :
   ```toml
   GEMINI_API_KEY = "votre_cle_api"
   GEMINI_DEV_MODEL = "gemini-3.5-flash-lite"
   GEMINI_PROD_MODELS = "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.5-flash-lite"
   APP_ACCESS_EMAIL = "foster@primebet.co.zw"
   APP_ACCESS_PASSCODE = "votre_mot_de_passe_workspace"
   APP_USERS_JSON = '{"foster@primebet.co.zw": {"name": "Mr. Foster"}}'
   PRIMEBET_AUTO_SCRAPE_HOURS = "6"
   ```
3. Ne jamais commiter `.env` ni aucune donnée personnelle joueur réelle.
