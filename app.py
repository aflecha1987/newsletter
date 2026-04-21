"""
Interfaz web de revisión y gestión de la newsletter.
Rutas principales:
  /              → redirige a /review
  /review        → artículos pendientes de revisión
  /approved      → artículos aprobados esta semana
  /newsletters   → historial de newsletters
  /newsletter/<id> → preview + envío
  /generate      → genera borrador semanal (POST)
  /fetch         → captura manual de noticias (POST)
"""
from flask import Flask, render_template, redirect, url_for, request, flash, jsonify
from database import (
    init_db, get_pending, get_approved, get_article, set_article_status,
    update_article, get_newsletters, get_newsletter, swap_newsletter_article,
    mark_newsletter_sent,
)
from generator import generate_newsletter_draft, render_newsletter_html
from mailer import send_newsletter
from scheduler import start_scheduler
from config import FLASK_SECRET_KEY, PORT
from datetime import date
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY


# ── Revisión de artículos pendientes ────────────────────────────────────────

@app.route("/")
def index():
    return redirect(url_for("review"))


@app.route("/review")
def review():
    articles = get_pending(limit=60)
    return render_template("review.html", articles=articles)


@app.route("/article/<int:article_id>/approve", methods=["POST"])
def approve(article_id):
    set_article_status(article_id, "approved")
    flash("Artículo aprobado.", "success")
    return redirect(request.referrer or url_for("review"))


@app.route("/article/<int:article_id>/discard", methods=["POST"])
def discard(article_id):
    set_article_status(article_id, "discarded")
    flash("Artículo descartado.", "info")
    return redirect(request.referrer or url_for("review"))


@app.route("/article/<int:article_id>/edit", methods=["GET", "POST"])
def edit_article(article_id):
    article = get_article(article_id)
    if not article:
        flash("Artículo no encontrado.", "danger")
        return redirect(url_for("review"))
    if request.method == "POST":
        update_article(article_id, {
            "title_es": request.form.get("title_es"),
            "summary_es": request.form.get("summary_es"),
            "category": request.form.get("category"),
            "score": int(request.form.get("score", 5)),
        })
        flash("Artículo actualizado.", "success")
        return redirect(url_for("review"))
    return render_template("edit_article.html", article=article)


# ── Artículos aprobados ──────────────────────────────────────────────────────

@app.route("/approved")
def approved():
    today = date.today().isocalendar()
    articles = get_approved(week=today[1], year=today[0])
    return render_template("approved.html", articles=articles, week=today[1], year=today[0])


# ── Generación de newsletter ─────────────────────────────────────────────────

@app.route("/generate", methods=["POST"])
def generate():
    today = date.today().isocalendar()
    week = int(request.form.get("week", today[1]))
    year = int(request.form.get("year", today[0]))
    try:
        nl_id = generate_newsletter_draft(week=week, year=year)
        render_newsletter_html(nl_id)
        flash(f"Borrador generado correctamente. Semana {week}/{year}.", "success")
        return redirect(url_for("newsletter_preview", nl_id=nl_id))
    except ValueError as e:
        flash(str(e), "danger")
        return redirect(url_for("approved"))
    except Exception as e:
        flash(f"Error generando newsletter: {e}", "danger")
        return redirect(url_for("approved"))


# ── Preview y envío ──────────────────────────────────────────────────────────

@app.route("/newsletters")
def newsletters():
    nls = get_newsletters()
    return render_template("newsletters.html", newsletters=nls)


@app.route("/newsletter/<int:nl_id>")
def newsletter_preview(nl_id):
    nl, articles = get_newsletter(nl_id)
    if not nl:
        flash("Newsletter no encontrado.", "danger")
        return redirect(url_for("newsletters"))
    today = date.today().isocalendar()
    # Artículos aprobados esta semana que NO están en el newsletter (para swap)
    week_approved = get_approved(week=nl["week_number"], year=nl["year"])
    included_ids = {a["id"] for a in articles}
    swap_pool = [a for a in week_approved if a["id"] not in included_ids]
    return render_template(
        "newsletter_preview.html",
        nl=nl, articles=articles, swap_pool=swap_pool
    )


@app.route("/newsletter/<int:nl_id>/swap", methods=["POST"])
def swap_article(nl_id):
    old_id = int(request.form["old_id"])
    new_id = int(request.form["new_id"])
    swap_newsletter_article(nl_id, old_id, new_id)
    render_newsletter_html(nl_id)  # re-renderiza con el cambio
    flash("Artículo intercambiado y newsletter actualizado.", "success")
    return redirect(url_for("newsletter_preview", nl_id=nl_id))


@app.route("/newsletter/<int:nl_id>/send", methods=["POST"])
def send(nl_id):
    recipients = request.form.get("recipients", "").split(",")
    recipients = [r.strip() for r in recipients if r.strip()]
    ok = send_newsletter(nl_id, recipients or None)
    if ok:
        flash("Newsletter enviado correctamente.", "success")
    else:
        flash("Error al enviar. Revisa los logs y la configuración SMTP.", "danger")
    return redirect(url_for("newsletter_preview", nl_id=nl_id))


@app.route("/newsletter/<int:nl_id>/rerender", methods=["POST"])
def rerender(nl_id):
    render_newsletter_html(nl_id)
    flash("HTML regenerado.", "success")
    return redirect(url_for("newsletter_preview", nl_id=nl_id))


# ── Captura manual ───────────────────────────────────────────────────────────

@app.route("/fetch", methods=["POST"])
def manual_fetch():
    from fetcher import run_fetch
    count = run_fetch()
    flash(f"Captura completada. {count} artículos nuevos guardados.", "success")
    return redirect(url_for("review"))


if __name__ == "__main__":
    init_db()
    start_scheduler()
    app.run(host="0.0.0.0", port=PORT, debug=False)
