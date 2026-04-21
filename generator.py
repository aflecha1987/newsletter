"""
Genera el borrador de newsletter semanal usando Claude API.
Toma los artículos aprobados y produce: asunto, intro editorial y HTML listo para enviar.
"""
import json
from datetime import date
import anthropic
from config import ANTHROPIC_API_KEY, NEWSLETTER_ARTICLES
from database import get_approved, save_newsletter, get_newsletter, update_newsletter_html
import logging

log = logging.getLogger(__name__)


def _get_client():
    return anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


SYSTEM_PROMPT = """Eres el editor de "China Semana", una newsletter semanal en español
sobre los avances más interesantes de China en ciencia, tecnología, cultura y curiosidades.
Tu tono es informativo, optimista y riguroso. Evita el sensacionalismo político.
Responde SIEMPRE con JSON válido."""


def generate_newsletter_draft(week: int = None, year: int = None) -> int:
    """
    Crea un borrador de newsletter para la semana dada.
    Devuelve el id del newsletter creado.
    """
    today = date.today().isocalendar()
    week = week or today[1]
    year = year or today[0]

    approved = get_approved(week=week, year=year)
    if not approved:
        raise ValueError("No hay artículos aprobados para esta semana.")

    # Ordena por score y toma los mejores
    sorted_articles = sorted(approved, key=lambda r: r["score"], reverse=True)
    selected = sorted_articles[:NEWSLETTER_ARTICLES]

    articles_text = "\n\n".join(
        f"[{i+1}] {a['title_es']}\nFuente: {a['source']}\nResumen: {a['summary_es']}\nCategoría: {a['category']}"
        for i, a in enumerate(selected)
    )

    prompt = f"""Semana {week} de {year}.

Tienes estos {len(selected)} artículos seleccionados:

{articles_text}

Genera un JSON con:
- subject: asunto del email (atractivo, en español, max 60 caracteres)
- intro: párrafo editorial introductorio (150-200 palabras, en español, cálido y curioso)
- order: lista de números del 1 al {len(selected)} en el orden de presentación recomendado (de más a menos impactante)

Devuelve solo el JSON."""

    if not ANTHROPIC_API_KEY:
        subject = f"🇨🇳 China Semana #{week} — Lo mejor de la semana"
        intro = "Esta semana China nos trae avances fascinantes en ciencia, tecnología y cultura. A continuación, una selección de las noticias más destacadas."
        order = list(range(1, len(selected) + 1))
    else:
        client = _get_client()
        msg = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        data = json.loads(msg.content[0].text)
        subject = data.get("subject", f"China Semana #{week}")
        intro = data.get("intro", "")
        order = data.get("order", list(range(1, len(selected) + 1)))

    # Reordena según la sugerencia de Claude
    ordered_articles = []
    for pos in order:
        idx = int(pos) - 1
        if 0 <= idx < len(selected):
            ordered_articles.append(selected[idx])

    article_ids = [a["id"] for a in ordered_articles]
    nl_id = save_newsletter(week, year, subject, intro, article_ids)
    log.info("Newsletter borrador creado: id=%d semana=%d/%d", nl_id, week, year)
    return nl_id


def render_newsletter_html(nl_id: int) -> str:
    """Renderiza el HTML final del newsletter a partir de los datos en DB."""
    from jinja2 import Environment, FileSystemLoader
    import os
    env = Environment(loader=FileSystemLoader(os.path.join(os.path.dirname(__file__), "templates")))
    tmpl = env.get_template("email_newsletter.html")
    nl, articles = get_newsletter(nl_id)
    html = tmpl.render(newsletter=nl, articles=articles)
    update_newsletter_html(nl_id, html)
    return html
