from datetime import timedelta
from decimal import Decimal

from django import forms
from django.conf import settings
from django.utils import timezone
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from bvapp.invoice_store import INVOICE_NUMERIC_FIELDS, InvoiceStore
from bvapp.models import Plant
from bvapp.rules import parse_period, validate_nonnegative


def invoice_example_initial():
    plant = Plant.objects.order_by("name").first()
    if plant is None:
        return {}
    day = timedelta(days=1)
    candidate = (timezone.localdate().replace(day=1) - day).replace(day=1)
    occupied = {invoice.period for invoice in InvoiceStore(settings.BVAPP_INVOICE_FILE).list(include_deleted=True)
                if invoice.plant_id == plant.pk}
    while candidate in occupied:
        if candidate.year == 1 and candidate.month == 1:
            return {}
        candidate = (candidate - day).replace(day=1)

    return {
        "plant": plant.pk,
        "period": candidate.isoformat()[:7],
        "injected": "950.00",
        "consumed": "320.00",
        "credits": "120.00",
        "amount": "185.50",
    }


def invoice_number(label):
    return forms.DecimalField(
        label=label,
        max_digits=12,
        decimal_places=2,
        error_messages={"required": "Campo obrigatório."},
    )


class InvoiceForm(forms.Form):
    plant = forms.ModelChoiceField(
        label="Usina",
        queryset=Plant.objects.all(),
        error_messages={"required": "Campo obrigatório."},
    )
    period = forms.CharField(
        label="Mês/ano", max_length=7,
        widget=forms.TextInput(attrs={"placeholder": "AAAA-MM"}),
        error_messages={"required": "Campo obrigatório."},
    )

    injected = invoice_number("Energia injetada (kWh)")
    consumed = invoice_number("Energia consumida (kWh)")
    credits = invoice_number("Créditos de energia (kWh)")
    amount = invoice_number("Valor financeiro (R$)")
    pdf_file = forms.FileField(
        label="PDF da fatura (opcional)",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".pdf,application/pdf"}),
    )

    def clean_period(self):
        try:
            return parse_period(self.cleaned_data["period"])
        except ValueError as error:
            raise forms.ValidationError(str(error)) from error

    def clean_pdf_file(self):
        attachment = self.cleaned_data["pdf_file"]
        if not attachment:
            return None
        if not attachment.name.lower().endswith(".pdf"):
            raise forms.ValidationError("Anexe um PDF válido.")
        try:
            PdfReader(attachment, strict=True)
        except (PyPdfError, OSError, ValueError, OverflowError, RecursionError) as error:
            raise forms.ValidationError("Anexe um PDF válido.") from error
        attachment.seek(0)
        return attachment

    def clean(self):
        data = super().clean()
        for field in INVOICE_NUMERIC_FIELDS:
            if field in data:
                try:
                    data[field] = validate_nonnegative(data[field]).quantize(Decimal("0.01"))
                except ValueError as error:
                    self.add_error(field, str(error))
        return data


class InvoiceDeletionForm(forms.Form):
    reason = forms.CharField(
        label="Motivo da exclusão", max_length=500, widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"required": "Informe o motivo da exclusão."},
    )
