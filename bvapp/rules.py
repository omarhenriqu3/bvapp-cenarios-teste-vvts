"""Regras do domínio usadas pelo coletor e pela injeção mensal."""
import re
from dataclasses import dataclass
from datetime import date, timedelta, timezone
from decimal import Decimal

TREASURER = "Tesoureiro"
MANAGER = "Gestor"
OPERATOR = "Operador de Usina"
TECHNICIAN = "Técnico de Manutenção"

COLLECTION_INTERVAL = timedelta(minutes=15)
COLLECTION_TIMEOUT_SECONDS = 30
COLLECTION_TIMEZONE = timezone(timedelta(hours=-3))
EVENT_DEDUP_WINDOW = timedelta(minutes=1)


def measurement_timestamp(value):
    return value.astimezone(COLLECTION_TIMEZONE).isoformat(timespec="seconds")


def may_write_invoice(roles):
    return TREASURER in roles


def may_delete_invoice(roles):
    return MANAGER in roles


def parse_period(value):
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", value):
        raise ValueError("Informe o mês e ano no formato AAAA-MM.")
    try:
        return date.fromisoformat(f"{value}-01")
    except ValueError:
        raise ValueError("Informe um mês e ano válidos.") from None


def validate_nonnegative(value: Decimal):
    if not value.is_finite() or value < 0:
        raise ValueError("Informe um valor zero ou maior.")
    return value


def next_cycle(reference, now):
    elapsed_intervals = (now - reference) // COLLECTION_INTERVAL
    return reference + COLLECTION_INTERVAL * (max(elapsed_intervals, 0) + 1)


@dataclass(frozen=True)
class CollectionPolicy:
    timeout: float
    retry_interval: int
    retries: int

    def __post_init__(self):
        if self.timeout <= 0 or self.retry_interval <= 0 or self.retries < 0:
            raise ValueError("Timeout e intervalo devem ser positivos. Tentativas extras não podem ser negativas.")

    def retry_at(self, scheduled_cycle, now, retry_count):
        candidate = now + timedelta(seconds=self.retry_interval)
        if retry_count < self.retries and candidate < next_cycle(scheduled_cycle, now):
            return candidate
        return None
