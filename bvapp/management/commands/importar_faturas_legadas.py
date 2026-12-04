"""Copia faturas do banco de uma versão anterior para o armazenamento JSON."""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.migrations.loader import MigrationLoader

from bvapp.invoice_store import INVOICE_NUMERIC_FIELDS, InvoiceRecord, InvoiceStore


class Command(BaseCommand):
    help = "Copia faturas do projeto anterior para um arquivo JSON vazio."

    def handle(self, *args, **options):
        if "bvapp_invoice" not in connection.introspection.table_names():
            self.stdout.write("Nenhuma tabela de faturas anterior encontrada.")
            return
        historical = MigrationLoader(connection).project_state(
            ("bvapp", "0003_instante_real_das_tentativas"),
        ).apps.get_model("bvapp", "Invoice")
        records = [
            InvoiceRecord(
                pk=invoice.pk, plant_id=invoice.plant_id, plant=invoice.plant.name,
                period=invoice.period, deleted_at=invoice.deleted_at, deletion_reason=invoice.deletion_reason,
                pdf_file=bytes(invoice.pdf_file) if invoice.pdf_file is not None else None,
                **{field: getattr(invoice, field) for field in INVOICE_NUMERIC_FIELDS},
            )
            for invoice in historical.objects.select_related("plant").order_by("pk")
        ]
        try:
            InvoiceStore(settings.BVAPP_INVOICE_FILE).import_into_empty_store(records)
        except FileExistsError as error:
            raise CommandError(str(error)) from error
        self.stdout.write(self.style.SUCCESS(f"{len(records)} fatura(s) copiada(s) para o JSON."))
