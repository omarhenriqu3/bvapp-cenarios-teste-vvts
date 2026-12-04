"""Integração HTTP com a fonte de inversores e persistência das coletas."""
import json
import logging
from datetime import datetime, timezone as utc_timezone
from decimal import Decimal, InvalidOperation
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

from django.db import transaction
from django.utils import timezone

from bvapp.models import Attempt, Event, Inverter, Plant, Reading
from bvapp.rules import next_cycle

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

    def tick(self):
        for info in self.source.inventory():
            try:
                self.process_inverter(info)
            except (KeyError, TypeError, ValueError) as error:
                # Um item de inventário malformado não impede os demais.
                logger.warning("Inversor ignorado: %s", error)

    def process_inverter(self, info):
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
            Inverter.objects.filter(pk=inverter.pk).update(plant=plant, active=active)
        if not active:
            return
        if inverter.reading_due is None:
            Inverter.objects.filter(pk=inverter.pk, reading_due__isnull=True).update(
                reading_cycle=now, reading_due=now, event_due=now,
            )
            inverter.refresh_from_db()
        if inverter.reading_due <= now:
            self.collect_reading(inverter, now)
        if inverter.event_due <= now:
            self.collect_events(inverter, now)

    def collect_reading(self, inverter, now):
        due = inverter.reading_due
        error = ""
        value = None
        try:
            payload = self.source.call(inverter.code, "reading")
            value = Decimal(str(payload["value"]))
            if not value.is_finite() or abs(value) >= Decimal("1000000000000"):
                raise ValueError("Grandeza inválida.")
        except (SourceError, InvalidOperation, KeyError, TypeError, ValueError) as exc:
            error = str(exc) or type(exc).__name__
        completed = timezone.now()
        after_attempt = now if self.use_source_clock else completed
        retry_at = self.policy.retry_at(inverter.reading_cycle, after_attempt, inverter.retry_count) if error else None
        next_at = retry_at or next_cycle(inverter.reading_cycle, after_attempt)
        cycle = inverter.reading_cycle if retry_at else next_at
        with transaction.atomic():
            updated = Inverter.objects.filter(pk=inverter.pk, reading_due=due).update(
                reading_cycle=cycle, reading_due=next_at,
                retry_count=inverter.retry_count + 1 if retry_at else 0,
            )
            if not updated:
                return
            if not error:
                Reading.objects.create(inverter=inverter, scheduled_at=due, collected_at=now,
                                       value=value, completed_at=completed)
            Attempt.objects.create(inverter=inverter, phase="leitura", status="falha" if error else "ok",
                                   scheduled_at=due, next_at=next_at, detail=error[:240])

    def collect_events(self, inverter, now):
        due = inverter.event_due
        attempts = []
        events = []
        try:
            response = self.source.call(inverter.code, "probe")
            if not isinstance(response, dict) or response.get("online") is not True:
                raise SourceError("Comunicação indisponível.")
            attempts.append(("sondagem", "ok", ""))
        except SourceError as error:
            attempts.append(("sondagem", "falha", str(error)))
        if attempts[-1][1] == "ok":
            try:
                payload = self.source.call(inverter.code, "events")
                if not isinstance(payload, list):
                    raise SourceError("Lista de eventos inválida.")
                events, errors = self.process_events_payload(payload)
                attempts.append(("eventos", "falha" if errors else "ok", "; ".join(errors)))
            except SourceError as error:
                attempts.append(("eventos", "falha", str(error)))
        next_at = next_cycle(due, now if self.use_source_clock else timezone.now())
        with transaction.atomic():
            if not Inverter.objects.filter(pk=inverter.pk, event_due=due).update(event_due=next_at):
                return
            for event in events:
                Event.objects.get_or_create(inverter=inverter, **event)
            for phase, status, detail in attempts:
                Attempt.objects.create(inverter=inverter, phase=phase, status=status,
                                       scheduled_at=due, next_at=next_at, detail=detail[:240])

    @staticmethod
    def process_events_payload(payload):
        events, errors = [], []
        for item in payload:
            try:
                kind, description = item["kind"], item["description"]
                if not isinstance(kind, str) or not kind.strip() or len(kind) > 100:
                    raise ValueError("Tipo de evento inválido.")
                if not isinstance(description, str) or not description.strip() or len(description) > 500:
                    raise ValueError("Descrição de evento inválida.")
                events.append({"occurred_at": aware_datetime(item["occurred_at"]), "kind": kind,
                               "description": description})
            except (KeyError, TypeError, ValueError) as error:
                errors.append(str(error))
        return events, errors


def aware_datetime(value):
    point = datetime.fromisoformat(value)
    if point.utcoffset() is None:
        raise ValueError("Informe timestamp com fuso horário.")
    return point.astimezone(utc_timezone.utc)
