"""Integração HTTP com a fonte de inversores e persistência das coletas."""
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone as utc_timezone
from decimal import Decimal, InvalidOperation
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import urlopen

from django.db import connections, transaction
from django.utils import timezone

from bvapp.models import Attempt, Event, Inverter, Plant, Reading
from bvapp.rules import EVENT_DEDUP_WINDOW, next_cycle

logger = logging.getLogger(__name__)


class SourceError(Exception):
    """Falha de comunicação ou resposta inválida da fonte."""


class InverterSource:
    def __init__(self, url, timeout):
        self.url = url.rstrip("/")
        self.timeout = timeout

    def load(self, path):
        try:
            with urlopen(f"{self.url}/{path}", timeout=self.timeout) as response:
                return json.load(response)
        except HTTPError as error:
            with error:
                try:
                    reason = json.load(error).get("error")
                except (AttributeError, OSError, ValueError):
                    reason = None
            raise SourceError(str(reason or error)) from error
        except (URLError, OSError, ValueError) as error:
            raise SourceError(str(error)) from error

    def inventory(self):
        rows = self.load("inverters")
        if not isinstance(rows, list):
            raise SourceError("Inventário da fonte inválido.")
        return rows

    def call(self, code, operation):
        return self.load(f"inverters/{quote(code, safe='')}/{operation}")


class Collector:
    def __init__(self, source, policy, use_source_clock=False):
        self.source = source
        self.policy = policy
        self.use_source_clock = use_source_clock
        self._writes = Lock()

    def tick(self):
        # Chamadas de rede independentes. As escritas SQLite permanecem serializadas.
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(self.process_inverter, self.source.inventory()))

    def process_inverter(self, info):
        try:
            with self._writes:
                inverter, now = self.prepare_inverter(info)
            if not inverter.active:
                return
            if inverter.reading_due <= now:
                self.collect_reading(inverter, now)
            if inverter.event_due <= now:
                self.collect_events(inverter, now)
        except (KeyError, TypeError, ValueError) as error:
            logger.warning("Inversor ignorado: %s", error)
        finally:
            connections.close_all()

    def prepare_inverter(self, info):
        code = info["code"]
        plant_name = info["plant"]
        active = info["active"]
        if not isinstance(code, str) or not code or len(code) > 100:
            raise ValueError("Identificador de inversor inválido.")
        if not isinstance(plant_name, str) or not plant_name or len(plant_name) > 120:
            raise ValueError("Nome de usina inválido.")
        if not isinstance(active, bool):
            raise ValueError("Situação do inversor inválida.")
        now = timezone.now()
        if self.use_source_clock and info.get("now"):
            now = aware_datetime(info["now"])
        plant, _ = Plant.objects.get_or_create(name=plant_name)
        inverter, _ = Inverter.objects.get_or_create(code=code, defaults={"plant": plant, "active": active})
        if inverter.plant_id != plant.pk or inverter.active != active:
            inverter.plant = plant
            inverter.active = active
            inverter.save(update_fields=("plant", "active"))
        if active and inverter.reading_due is None:
            Inverter.objects.filter(pk=inverter.pk, reading_due__isnull=True).update(
                reading_cycle=now, reading_due=now, event_due=now,
            )
            inverter.refresh_from_db()
        return inverter, now

    def collect_reading(self, inverter, now):
        due = inverter.reading_due
        error = ""
        values = {}
        try:
            payload = self.source.call(inverter.code, "reading")
            if not isinstance(payload, dict):
                raise ValueError("Resposta de medição inválida.")
            if payload.get("code", inverter.code) != inverter.code:
                raise ValueError("A leitura informa o identificador de outro inversor.")
            for field in ("power", "energy"):
                value = Decimal(str(payload[field]))
                if not value.is_finite() or abs(value) >= Decimal("1000000000000"):
                    raise ValueError(f"Grandeza inválida: {field}.")
                values[field] = value
        except (SourceError, InvalidOperation, KeyError, TypeError, ValueError) as exc:
            error = str(exc) or type(exc).__name__
        completed = timezone.now()
        after_attempt = now if self.use_source_clock else completed
        retry_at = self.policy.retry_at(inverter.reading_cycle, after_attempt, inverter.retry_count) if error else None
        exhausted = bool(error and retry_at is None)
        next_at = retry_at or next_cycle(inverter.reading_cycle, after_attempt)
        cycle = inverter.reading_cycle if retry_at else next_at
        with self._writes, transaction.atomic():
            updated = Inverter.objects.filter(pk=inverter.pk, reading_due=due).update(
                reading_cycle=cycle,
                reading_due=next_at,
                retry_count=inverter.retry_count + 1 if retry_at else 0,
                offline=exhausted or bool(error and inverter.offline),
            )
            if not updated:
                return
            if not error:
                Reading.objects.create(
                    inverter=inverter,
                    scheduled_at=due,
                    collected_at=now.replace(microsecond=0),
                    completed_at=completed,
                    **values,
                )
            Attempt.objects.create(
                inverter=inverter,
                phase="leitura",
                status="falha" if error else "ok",
                scheduled_at=due,
                next_at=next_at,
                detail=error[:240],
                exhausted=exhausted,
                recorded_at=after_attempt,
            )

    def collect_events(self, inverter, now):
        due = inverter.event_due
        attempts, events = self.fetch_events(inverter.code, now)
        next_at = next_cycle(due, attempts[-1][3])
        with self._writes, transaction.atomic():
            if not Inverter.objects.filter(pk=inverter.pk, event_due=due).update(event_due=next_at):
                return
            for event in sorted(events, key=lambda item: item["occurred_at"]):
                self.persist_occurrence(inverter, event)
            for phase, status, detail, recorded_at in attempts:
                Attempt.objects.create(
                    inverter=inverter,
                    phase=phase,
                    status=status,
                    scheduled_at=due,
                    next_at=next_at,
                    detail=detail[:240],
                    recorded_at=recorded_at,
                )

    def fetch_events(self, code, now):
        # Em produção registra a hora da resposta; no Selenium usa o relógio da fonte.
        def recorded_at():
            return now if self.use_source_clock else timezone.now()

        try:
            response = self.source.call(code, "probe")
            if not isinstance(response, dict) or response.get("online") is not True:
                raise SourceError("Comunicação indisponível.")
        except SourceError as error:
            return [("sondagem", "falha", str(error), recorded_at())], []

        probe = ("sondagem", "ok", "", recorded_at())
        try:
            payload = self.source.call(code, "events")
            if not isinstance(payload, list):
                raise SourceError("Lista de eventos inválida.")
        except SourceError as error:
            return [probe, ("eventos", "falha", str(error), recorded_at())], []

        events, errors = self.process_events_payload(payload)
        attempt = ("eventos", "falha" if errors else "ok", "; ".join(errors), recorded_at())
        return [probe, attempt], events

    @staticmethod
    def persist_occurrence(inverter, event):
        occurrence = event["occurred_at"]
        duplicate = Event.objects.filter(
            inverter=inverter, kind=event["kind"], description=event["description"],
            occurred_at__gt=occurrence - EVENT_DEDUP_WINDOW,
            occurred_at__lt=occurrence + EVENT_DEDUP_WINDOW,
        ).exists()
        if not duplicate:
            Event.objects.create(inverter=inverter, **event)

    @staticmethod
    def process_events_payload(payload):
        events, errors = [], []
        for item in payload:
            try:
                kind, description, severity = item["kind"], item["description"], item["severity"]
                if kind not in Event.Kind.values:
                    raise ValueError("Tipo de evento inválido.")
                if severity not in Event.Severity.values:
                    raise ValueError("Nível de severidade inválido.")
                if not isinstance(description, str) or not description.strip() or len(description) > 500:
                    raise ValueError("Descrição de evento inválida.")
                events.append({"occurred_at": aware_datetime(item["occurred_at"]), "kind": kind,
                               "description": description, "severity": severity})
            except (KeyError, TypeError, ValueError) as error:
                errors.append(str(error))
        return events, errors


def aware_datetime(value):
    point = datetime.fromisoformat(value)
    if point.utcoffset() is None:
        raise ValueError("Informe timestamp com fuso horário.")
    return point.astimezone(utc_timezone.utc)
