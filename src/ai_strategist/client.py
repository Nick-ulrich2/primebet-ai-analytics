from __future__ import annotations

import logging
import os
import time
from typing import TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

DEFAULT_DEV_MODEL = "gemini-3.5-flash-lite"
DEFAULT_PROD_MODELS = ["gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.5-flash-lite"]


def get_gemini_settings() -> tuple[str, str, list[str]]:
    """Charge la clé API, le modèle dev et la liste ordonnée de fallback prod."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GEMINI_API_KEY manquante dans .env")
    dev_model = os.getenv("GEMINI_DEV_MODEL", DEFAULT_DEV_MODEL).strip() or DEFAULT_DEV_MODEL
    raw_prod = os.getenv("GEMINI_PROD_MODELS", "")
    prod_models = [m.strip() for m in raw_prod.split(",") if m.strip()] or list(DEFAULT_PROD_MODELS)
    if not prod_models:
        raise ValueError("Aucun modèle de production valide trouvé dans .env")

    return api_key, dev_model, prod_models


def generate_structured_output(
    user_prompt: str,
    system_prompt: str,
    response_schema: type[T],
    temperature: float = 0.2,
    use_prod_fallback: bool = False,
) -> tuple[T, str]:
    """Appelle Gemini avec Pydantic et retourne (objet_valide, nom_du_modele_utilise)."""
    api_key, dev_model, prod_models = get_gemini_settings()
    client = genai.Client(api_key=api_key)

    candidates = prod_models if use_prod_fallback else [dev_model]

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=temperature,
        response_mime_type="application/json",
        response_schema=response_schema,
    )

    last_error: Exception | None = None
    for idx, model_name in enumerate(candidates):
        try:
            response = client.models.generate_content(
                model=model_name, contents=user_prompt, config=config
            )
            if not response.text:
                raise RuntimeError("Réponse vide renvoyée par l'API Gemini.")

            parsed = response_schema.model_validate_json(response.text)
            return parsed, model_name

        except Exception as exc:
            last_error = exc
            logger.warning("Échec sur %s : %s", model_name, exc)
            if idx < len(candidates) - 1:
                time.sleep(1.5)

    raise RuntimeError(
        f"Tous les modèles Gemini ont échoué ({candidates}). Dernière erreur : {last_error}"
    )


if __name__ == "__main__":
    class PingCheck(BaseModel):
        status: str
        message: str

    res, used_model = generate_structured_output(
        user_prompt="Réponds avec status='ok' et confirme que la connexion Primebet fonctionne.",
        system_prompt="Tu es un assistant technique concis.",
        response_schema=PingCheck,
        use_prod_fallback=False,
    )
    print(f"Modèle utilisé : {used_model}")
    print(res.model_dump_json(indent=2))