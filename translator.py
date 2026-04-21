"""
Usa Claude API para:
1. Traducir título y resumen al español.
2. Categorizar el artículo.
3. Puntuar su relevancia (1-10).
"""
import json
import anthropic
from config import ANTHROPIC_API_KEY
import logging

log = logging.getLogger(__name__)

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


SYSTEM_PROMPT = """Eres un asistente editorial especializado en noticias sobre China.
Tu tarea es procesar artículos periodísticos en inglés para una newsletter semanal en español
sobre China: ciencia, tecnología, innovación, cultura y curiosidades.
Responde SIEMPRE con JSON válido, sin texto adicional."""

ENRICH_PROMPT = """Procesa este artículo y devuelve un JSON con exactamente estas claves:
- title_es: título traducido al español (natural, periodístico)
- summary_es: resumen en español de 2-3 oraciones, informativo y atractivo
- category: una de [ciencia, tecnología, economía, cultura, curiosidad, medio_ambiente, general]
- score: entero 1-10 (10 = muy relevante, interesante y positivo/neutral; penaliza sensacionalismo político)

Artículo:
Título: {title}
Fuente: {source}
Resumen: {summary}

Devuelve solo el JSON."""


def enrich_article(article: dict) -> dict | None:
    if not ANTHROPIC_API_KEY:
        # Sin API key: devuelve el artículo sin enriquecer
        article.setdefault("title_es", article["title"])
        article.setdefault("summary_es", article.get("summary", ""))
        article.setdefault("category", "general")
        article.setdefault("score", 5)
        return article

    prompt = ENRICH_PROMPT.format(
        title=article.get("title", ""),
        source=article.get("source", ""),
        summary=article.get("summary", "")[:800],
    )

    try:
        client = _get_client()
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001",  # rápido y barato para enriquecimiento masivo
            max_tokens=512,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        data = json.loads(msg.content[0].text)
        article["title_es"] = data.get("title_es", article["title"])
        article["summary_es"] = data.get("summary_es", article.get("summary", ""))
        article["category"] = data.get("category", "general")
        article["score"] = int(data.get("score", 5))
        return article
    except Exception as e:
        log.warning("Error enriqueciendo '%s': %s", article.get("title", ""), e)
        article.setdefault("title_es", article["title"])
        article.setdefault("summary_es", article.get("summary", ""))
        article.setdefault("category", "general")
        article.setdefault("score", 5)
        return article
