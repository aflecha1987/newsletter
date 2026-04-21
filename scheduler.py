"""
Lanza el scheduler de fondo cuando app.py arranca.
- Captura de noticias: todos los días a las 08:00
- Aviso semanal en consola: viernes a las 09:00 (recordatorio para generar newsletter)
"""
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
import logging

log = logging.getLogger(__name__)


def _fetch_job():
    from fetcher import run_fetch
    run_fetch()


def _weekly_reminder():
    log.info(
        "Recordatorio: Es viernes. Abre http://localhost:5000/approved "
        "para revisar artículos y generar el newsletter semanal."
    )


def start_scheduler():
    scheduler = BackgroundScheduler(timezone="Europe/Madrid")
    scheduler.add_job(_fetch_job, CronTrigger(hour=8, minute=0), id="daily_fetch", replace_existing=True)
    scheduler.add_job(_weekly_reminder, CronTrigger(day_of_week="fri", hour=9, minute=0), id="weekly_reminder", replace_existing=True)
    scheduler.start()
    log.info("Scheduler iniciado: captura diaria 08:00, recordatorio viernes 09:00.")
    return scheduler
