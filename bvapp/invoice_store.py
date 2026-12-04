"""Persistência independente do Django para o CRUD de faturas."""
import json
import os
from base64 import b64decode, b64encode
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

from filelock import FileLock

INVOICE_NUMERIC_FIELDS = ("injected", "consumed", "credits", "amount")


class DuplicateInvoice(ValueError):
    """A usina já tem uma fatura para o período."""


class InvoiceNotFound(LookupError):
    """O registro não está no histórico ativo."""


@dataclass(frozen=True)
class InvoiceRecord:
    pk: int
    plant_id: int
    plant: str
    period: date
    injected: Decimal
    consumed: Decimal
    credits: Decimal
    amount: Decimal
    pdf_file: bytes | None = None
    deleted_at: datetime | None = None
    deletion_reason: str = ""

    @property
    def has_pdf(self):
        return self.pdf_file is not None


class InvoiceStore:
    def __init__(self, path):
        self.path = Path(path)

    def list(self, *, period=None, include_deleted=False):
        with self._lock():
            records = self._read()
        return sorted(
            (record for record in records
             if (include_deleted or record.deleted_at is None) and (period is None or record.period == period)),
            key=lambda record: (-record.period.toordinal(), record.plant, record.pk),
        )

    def get(self, pk):
        with self._lock():
            records = self._read()
        return records[self._active_index(records, pk)]

    def create(self, **values):
        with self._lock():
            records = self._read()
            pk = max((record.pk for record in records), default=0) + 1
            invoice = InvoiceRecord(pk=pk, **values)
            self._check_unique(records, invoice)
            self._write([*records, invoice])
            return invoice

    def update(self, pk, **values):
        with self._lock():
            records = self._read()
            index = self._active_index(records, pk)
            invoice = replace(records[index], **values)
            self._check_unique(records, invoice)
            records[index] = invoice
            self._write(records)
            return invoice

    def delete(self, pk, *, deleted_at, reason):
        return self.update(pk, deleted_at=deleted_at, deletion_reason=reason)

    def import_into_empty_store(self, records):
        if not records:
            return
        with self._lock():
            if self._read():
                raise FileExistsError("O JSON já contém faturas. Importe em um arquivo vazio.")
            self._write(records)

    def _lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return FileLock(f"{self.path}.lock")

    @staticmethod
    def _active_index(records, pk):
        for index, record in enumerate(records):
            if record.pk == pk and record.deleted_at is None:
                return index
        raise InvoiceNotFound(pk)

    @staticmethod
    def _check_unique(records, invoice):
        if any(
            other.pk != invoice.pk and (other.plant_id, other.period) == (invoice.plant_id, invoice.period)
            for other in records
        ):
            raise DuplicateInvoice("Já existe uma fatura para essa usina e período.")

    def _read(self):
        try:
            with self.path.open(encoding="utf-8") as stream:
                items = json.load(stream)
        except FileNotFoundError:
            return []
        if not isinstance(items, list):
            raise ValueError("O arquivo de faturas deve conter uma lista JSON.")
        return [self._decode(item) for item in items]

    def _write(self, records):
        temporary = None
        try:
            with NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=self.path.parent, prefix=".faturas-", delete=False,
            ) as stream:
                temporary = Path(stream.name)
                json.dump([self._encode(record) for record in records], stream, indent=2, ensure_ascii=False)
                stream.write("\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @staticmethod
    def _encode(record):
        return {
            **asdict(record),
            "period": record.period.isoformat(),
            **{field: str(getattr(record, field)) for field in INVOICE_NUMERIC_FIELDS},
            "pdf_file": b64encode(record.pdf_file).decode("ascii") if record.pdf_file is not None else None,
            "deleted_at": record.deleted_at.isoformat() if record.deleted_at else None,
        }

    @staticmethod
    def _decode(item):
        return InvoiceRecord(
            **{
                **item,
                "period": date.fromisoformat(item["period"]),
                **{field: Decimal(item[field]) for field in INVOICE_NUMERIC_FIELDS},
                "pdf_file": b64decode(item["pdf_file"], validate=True) if item["pdf_file"] is not None else None,
                "deleted_at": datetime.fromisoformat(item["deleted_at"]) if item["deleted_at"] else None,
            }
        )
