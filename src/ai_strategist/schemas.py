from __future__ import annotations

from pydantic import BaseModel, Field


class MatchRecommendation(BaseModel):
    match_label: str = Field(..., description="Ex: Chelsea FC vs Crystal Palace")
    competition: str = Field(..., description="Ex: Premier League ou UEFA Champions League")
    kickoff_time_utc: str = Field(..., description="Date/heure UTC exacte issue du contexte live")
    suggested_odds_angle: str = Field(..., description="Angle de pari / cotes 1-X-2 observées")
    promo_hook: str = Field(..., description="Accroche marketing liée au match et aux promos actives")



class CampaignKPIs(BaseModel):
    primary_metric: str = Field(..., description="Indicateur principal de succès (ex: taux de réactivation)")
    target_horizon_days: int = Field(..., ge=1, le=90, description="Horizon d'évaluation en jours (ex: 7 ou 30)")
    success_criteria: list[str] = Field(..., min_length=1, description="Critères de succès pour l'analyse de la campagne")

class MarketingBrief(BaseModel):
    brief_title: str = Field(..., description="Titre exécutif court du cahier des charges")
    target_segment: str = Field(..., description="Nom exact du persona ciblé")
    eligible_critical_players: int = Field(..., ge=0, description="Joueurs critiques éligibles hors Jeu Responsable")
    responsible_gambling_excluded_count: int = Field(..., ge=0, description="Joueurs exclus pour drapeau Jeu Responsable")
    recommended_lever: str = Field(..., description="Levier marketing prioritaire (ex: Free Bets)")
    campaign_objective: str = Field(..., description="Objectif business chiffré (score de priorité, sans promettre de probabilité exacte)")
    free_bet_mechanics: list[str] = Field(..., min_length=1, description="Règles concrètes du Free Bet : mise min, cotes, durée de validité en USD")
    local_payment_integration: list[str] = Field(..., min_length=1, description="Comment intégrer EcoCash, OneMoney, InnBucks, Omari")
    operational_instructions: list[str] = Field(..., min_length=1, description="Étapes claires pour l'équipe de Mr. Foster — jamais d'envoi automatique")
    compliance_guardrails: list[str] = Field(..., min_length=1, description="Rappel strict Jeu Responsable et limites budgétaires")
    featured_matches: list[MatchRecommendation] = Field(..., min_length=1, description="Matchs réels sélectionnés depuis le flux live")
    kpis: CampaignKPIs