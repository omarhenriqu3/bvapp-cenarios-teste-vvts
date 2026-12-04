"""Regras de persistência da fatura, exercitadas com JSON descartável."""
import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from bvapp.invoice_store import DuplicateInvoice, InvoiceNotFound, InvoiceStore

PERIOD = date(2026, 11, 1)
DELETED_AT = datetime(2026, 12, 4, tzinfo=timezone.utc)


class InvoiceStoreTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "faturas.json"
        self.store = InvoiceStore(self.path)
        self.fields = {
            "plant_id": 1, "plant": "Solar Alfa", "period": PERIOD,
            "injected": Decimal("950.00"), "consumed": Decimal("320.00"),
            "credits": Decimal("120.00"), "amount": Decimal("185.50"),
            "pdf_file": b"%PDF-1.4\nconteudo de teste",
        }

    def test_create_and_reopen_store(self):
        invoice = self.store.create(**self.fields)
        raw, = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((raw["period"], raw["amount"]), ("2026-11-01", "185.50"))
        self.assertEqual(InvoiceStore(self.path).get(invoice.pk).pdf_file, self.fields["pdf_file"])

    def test_query_filters_by_period(self):
        first = self.store.create(**self.fields)
        self.store.create(**{**self.fields, "period": date(2026, 10, 1)})
        self.assertEqual(self.store.list(period=PERIOD), [first])

    def test_update_preserves_existing_pdf(self):
        original = self.store.create(**self.fields)
        updated = self.store.update(original.pk, amount=Decimal("189.00"))
        self.assertEqual((updated.pk, updated.amount), (original.pk, Decimal("189.00")))
        self.assertEqual(InvoiceStore(self.path).get(original.pk).pdf_file, self.fields["pdf_file"])

    def test_delete_hides_record_and_keeps_unique_key(self):
        invoice = self.store.create(**self.fields)
        self.store.delete(invoice.pk, deleted_at=DELETED_AT, reason="Teste de exclusão")
        self.assertEqual(self.store.list(), [])
        deleted, = self.store.list(include_deleted=True)
        self.assertEqual((deleted.deleted_at, deleted.deletion_reason), (DELETED_AT, "Teste de exclusão"))
        with self.assertRaises(InvoiceNotFound):
            self.store.update(invoice.pk, amount=Decimal("2.00"))
        with self.assertRaises(DuplicateInvoice):
            self.store.create(**self.fields)

    def test_concurrent_duplicate_creates_one_record(self):
        def create():
            try:
                InvoiceStore(self.path).create(**self.fields)
            except DuplicateInvoice:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: create(), range(2)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(len(self.store.list()), 1)

    def test_invalid_json_is_preserved_on_attempted_write(self):
        self.path.write_text('{"faturas":', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.store.create(**self.fields)
        self.assertEqual(self.path.read_text(encoding="utf-8"), '{"faturas":')
