# Primebet AI Analytics

Projet **DME Systems** pour **Primebet Zimbabwe** (`primebet.co.zw`, devise `USD`) : segmentation joueurs, détection du risque de churn, veille marché en direct (Scrapy) et recommandations marketing par IA, présentés via un dashboard Streamlit.

## État d'avancement
- [x] **Phase 1 — Data Engineering & EDA** : nettoyage de 10 300 profils d'amorçage (38 variables)
- [x] **Phase 2A — Segmentation K-Means** (`src/ml_engine/segmentation.py`) : 4 personas dynamiques (Silhouette `0.1545`)
- [x] **Phase 2B — Scoring de Churn** (`src/ml_engine/churn_model.py`) : `HistGradientBoostingClassifier` sans leakage (ROC-AUC holdout `0.7763`, lift ~8x entre palier Faible et Critique)
- [x] **Phase 3 — Collecte Live Scrapy** (`src/collector/`) : API JSON Primebet (`Premier League`, `UEFA Champions League`, `Promotions`, `Crash Games` en USD) avec écriture atomique et `cached_fallback`
- [x] **Phase 4 — Agent IA Stratège** (`src/ai_strategist/`) : génération de cahiers des charges marketing via Gemini + Pydantic
- [ ] **Phase 5 — Dashboard Exécutif Streamlit** (`app.py`) : prototype provisoire en place, 8 écrans à implémenter
- [ ] **Phase 6 — Production sur vraies données & MLOps mensuel** : adaptateur ETL anonymisé, calibration des probabilités et module Conversion

## Structure
- `data/raw/` : datasets bruts (non suivis par Git)
- `data/processed/` : données nettoyées, profils JSON et contexte live Scrapy (`primebet_live_context.json`)
- `models/` : pipelines scikit-learn sérialisés (`.pkl`)
- `src/collector/` : crawler Scrapy multi-endpoints (`primebet_crawler`) + lanceur isolé (`run_scraper.py`)
- `src/ml_engine/` : segmentation (`segmentation.py`) et scoring churn (`churn_model.py`)
- `src/ai_strategist/` : construction du contexte, génération structurée du brief et rendu Markdown
- `app.py` : dashboard Streamlit *(en construction)*

## Démarrage (Windows PowerShell / Linux)
```bash
python -m venv .venv
# Linux/macOS : source .venv/bin/activate
# Windows PowerShell : .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Lancer la collecte marché en direct
python -m src.collector.run_scraper

# Lancer le dashboard (aperçu actuel)
streamlit run app.py
```

Mettre la clé Gemini dans `.env` : `GEMINI_API_KEY=...` (jamais commitée).
