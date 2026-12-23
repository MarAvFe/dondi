"""Worker loop (architecture §1): gaps and reminders (DEV-03), push delivery (ADR-007). One process."""

import logging
import time

from django.core.management.base import BaseCommand
from django.db import DatabaseError

from tracker import delivery, rides, rules

log = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Run timed jobs every 60 s."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run one tick and exit (tests, cron).")
        parser.add_argument("--interval", type=int, default=60)

    def handle(self, *args, once=False, interval=60, **options):
        seen = {}  # subject id -> last point id already turned into rides
        while True:
            try:
                rides.refresh_changed(seen)  # DRV-08.1: a new ride shows within one tick
                rules.check_gaps()
                delivery.send_pending()
            except DatabaseError:
                log.exception("worker tick failed; trying again next tick")
            if once:
                return
            time.sleep(interval)
