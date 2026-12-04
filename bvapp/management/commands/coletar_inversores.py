import os
from threading import Event

from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, close_old_connections

from bvapp.collector import Collector, InverterSource, SourceError
from bvapp.rules import COLLECTION_TIMEOUT_SECONDS, CollectionPolicy


class Command(BaseCommand):
    help = "Consulta a fonte HTTP continuamente e persiste medições e eventos."

    def add_arguments(self, parser):
        parser.add_argument("--uma-vez", action="store_true", help="Executa somente uma iteração.")
        parser.add_argument("--poll", type=float, default=1.0, help="Intervalo de verificação em segundos.")
        parser.add_argument("--relogio-da-fonte", action="store_true", help="Usa o relógio controlado do simulador.")

    def handle(self, *args, **options):
        try:
            policy = CollectionPolicy(
                timeout=float(os.getenv("BVAPP_SOURCE_TIMEOUT", str(COLLECTION_TIMEOUT_SECONDS))),
                retry_interval=int(os.getenv("BVAPP_RETRY_INTERVAL", "60")),
                retries=int(os.getenv("BVAPP_RETRIES", "2")),
            )
            if options["poll"] <= 0:
                raise ValueError("--poll deve ser positivo.")
        except ValueError as error:
            raise CommandError(str(error)) from error
        source = InverterSource(os.getenv("BVAPP_SIMULATOR_URL", "http://127.0.0.1:8765"), policy.timeout)
        worker = Collector(source, policy, use_source_clock=options["relogio_da_fonte"])
        pause = Event()
        try:
            while True:
                try:
                    worker.tick()
                except (SourceError, OperationalError) as error:
                    self.stderr.write(f"Coleta indisponível nesta iteração: {error}")
                    if options["uma_vez"]:
                        raise CommandError(str(error)) from error
                finally:
                    close_old_connections()
                if options["uma_vez"]:
                    return
                pause.wait(options["poll"])
        except KeyboardInterrupt:
            return
