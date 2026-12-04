from django import forms
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from bvapp.models import Invoice
from bvapp.rules import parse_period, validate_nonnegative


class InvoiceForm(forms.ModelForm):
    period = forms.CharField(
        label="Mês/ano", max_length=7,
        widget=forms.TextInput(attrs={"placeholder": "AAAA-MM"}),
        error_messages={"required": "Campo obrigatório."},
    )

    pdf_file = forms.FileField(
        label="PDF da fatura (opcional)",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".pdf,application/pdf"}),
    )

    class Meta:
        model = Invoice
        fields = ("plant", "period", "injected", "consumed", "credits", "amount")
        labels = {
            "plant": "Usina",
            "injected": "Energia injetada (kWh)",
            "consumed": "Energia consumida (kWh)",
            "credits": "Créditos de energia (kWh)",
            "amount": "Valor financeiro (R$)",
        }
        error_messages = {
            field: {"required": "Campo obrigatório."}
            for field in ("plant", "injected", "consumed", "credits", "amount")
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.period:
            self.initial["period"] = self.instance.period.isoformat()[:7]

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
        for field in ("injected", "consumed", "credits", "amount"):
            if field in data:
                try:
                    validate_nonnegative(data[field])
                except ValueError as error:
                    self.add_error(field, str(error))
        plant = data.get("plant")
        period = data.get("period")
        if plant and period and Invoice.objects.filter(plant=plant, period=period).exclude(pk=self.instance.pk).exists():
            self.add_error("period", "Já existe uma fatura para essa usina e período.")
        return data


class InvoiceDeletionForm(forms.Form):
    reason = forms.CharField(
        label="Motivo da exclusão", max_length=500, widget=forms.Textarea(attrs={"rows": 3}),
        error_messages={"required": "Informe o motivo da exclusão."},
    )
