from io import BytesIO

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import OuterRef, Q, Subquery
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from bvapp.forms import InvoiceDeletionForm, InvoiceForm, invoice_example_initial
from bvapp.invoice_store import INVOICE_NUMERIC_FIELDS, DuplicateInvoice, InvoiceNotFound, InvoiceStore
from bvapp.models import Attempt, Event, Inverter, Reading
from bvapp.rules import may_delete_invoice, may_write_invoice, measurement_timestamp, parse_period


def home(request):
    return render(request, "bvapp/home.html")


def roles(request):
    return set(request.user.groups.values_list("name", flat=True))


def denied(request):
    return render(request, "bvapp/denied.html", status=403)


@login_required
def invoices(request):
    period = request.GET.get("period", "").strip()
    error = ""
    try:
        normalized = parse_period(period) if period else None
    except ValueError as exc:
        records = []
        error = str(exc)
    else:
        records = InvoiceStore(settings.BVAPP_INVOICE_FILE).list(period=normalized)
    groups = roles(request)
    return render(request, "bvapp/invoices.html", {
        "invoices": records,
        "period": period,
        "filter_error": error,
        "may_write": may_write_invoice(groups),
        "may_delete": may_delete_invoice(groups),
    })


@login_required
@require_http_methods(["GET", "POST"])
def invoice_create(request):
    if not may_write_invoice(roles(request)):
        return denied(request)
    return invoice_form(request)


@login_required
@require_http_methods(["GET", "POST"])
def invoice_edit(request, pk):
    if not may_write_invoice(roles(request)):
        return denied(request)
    invoice = find_invoice(pk)
    return invoice_form(request, invoice)


def find_invoice(pk):
    try:
        return InvoiceStore(settings.BVAPP_INVOICE_FILE).get(pk)
    except InvoiceNotFound as error:
        raise Http404("Fatura não encontrada.") from error


def invoice_form(request, invoice=None):
    creating = invoice is None
    suggested = creating and request.method == "GET"
    if suggested:
        initial = invoice_example_initial()
    elif invoice:
        initial = {
            "plant": invoice.plant_id,
            "period": invoice.period.isoformat()[:7],
            **{field: getattr(invoice, field) for field in INVOICE_NUMERIC_FIELDS},
        }
    else:
        initial = {}
    form = InvoiceForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        plant = form.cleaned_data["plant"]
        values = {
            "plant_id": plant.pk,
            "plant": plant.name,
            "period": form.cleaned_data["period"],
            **{field: form.cleaned_data[field] for field in INVOICE_NUMERIC_FIELDS},
        }
        if attachment := form.cleaned_data["pdf_file"]:
            values["pdf_file"] = attachment.read()
        store = InvoiceStore(settings.BVAPP_INVOICE_FILE)
        try:
            if creating:
                store.create(**values)
            else:
                store.update(invoice.pk, **values)
        except DuplicateInvoice as error:
            form.add_error("period", str(error))
        except InvoiceNotFound as error:
            raise Http404("Fatura já excluída.") from error
        else:
            messages.success(request, "Fatura cadastrada." if creating else "Fatura atualizada.")
            return redirect("invoices")
    title = "Cadastrar fatura" if creating else "Editar fatura"
    return render(request, "bvapp/invoice_form.html", {
        "form": form, "title": title, "show_example": suggested and bool(initial),
    })


@login_required
@require_http_methods(["GET", "POST"])
def invoice_delete(request, pk):
    if not may_delete_invoice(roles(request)):
        return denied(request)
    invoice = find_invoice(pk)
    form = InvoiceDeletionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            InvoiceStore(settings.BVAPP_INVOICE_FILE).delete(
                pk, deleted_at=timezone.now(), reason=form.cleaned_data["reason"],
            )
        except InvoiceNotFound as error:
            raise Http404("Fatura já excluída.") from error
        messages.success(request, "Fatura excluída.")
        return redirect("invoices")
    return render(request, "bvapp/invoice_delete.html", {"invoice": invoice, "form": form})


@login_required
def invoice_pdf(request, pk):
    invoice = find_invoice(pk)
    if not invoice.has_pdf:
        raise Http404("Fatura sem PDF.")
    return FileResponse(
        BytesIO(invoice.pdf_file), as_attachment=True,
        filename=f"fatura-{invoice.pk}.pdf", content_type="application/pdf",
    )


def dashboard(request):
    code = request.GET.get("inverter", "").strip()
    failures = Attempt.objects.filter(inverter_id=OuterRef("pk"), exhausted=True).order_by("-pk")
    inverters = Inverter.objects.select_related("plant").annotate(
        last_failure=Subquery(failures.values("detail")[:1]),
    ).order_by("code")
    if code:
        inverters = inverters.filter(code=code)
    return render(request, "bvapp/dashboard.html", {"inverters": inverters, "code": code})


def measurements(request):
    code = request.GET.get("inverter", "").strip()
    readings = Reading.objects.select_related("inverter", "inverter__plant").order_by("collected_at", "pk")
    if code:
        readings = readings.filter(inverter__code=code)
    rows = [
        (reading.inverter.code, reading.inverter.plant.name, measurement_timestamp(reading.collected_at),
         display_decimal(reading.power), display_decimal(reading.energy),
         reading.completed_at.isoformat(), display_decimal(reading.value))
        for reading in readings
    ]
    return render_telemetry(
        request,
        code=code,
        title="Medições dos inversores",
        headers=("Inversor", "Usina", "Coletado em", "Potência (kW)", "Energia gerada (kWh)",
                 "Ciclo concluído em", "Leitura de versão anterior"),
        rows=rows,
        phases=("leitura",),
    )


def events(request):
    code = request.GET.get("inverter", "").strip()
    events = Event.objects.select_related("inverter", "inverter__plant").order_by("occurred_at", "pk")
    if code:
        events = events.filter(inverter__code=code)
    rows = [
        (event.inverter.code, event.inverter.plant.name, event.occurred_at.isoformat(),
         event.get_kind_display(), event.description, event.get_severity_display())
        for event in events
    ]
    return render_telemetry(
        request,
        code=code,
        title="Eventos dos inversores",
        headers=("Inversor", "Usina", "Ocorrido em", "Tipo", "Descrição", "Severidade"),
        rows=rows,
        phases=("sondagem", "eventos"),
        include_exhausted=True,
    )


def display_decimal(value):
    return format(value.normalize(), "f") if value is not None else "—"


def render_telemetry(request, *, code, title, headers, rows, phases, include_exhausted=False):
    criteria = Q(phase__in=phases)
    if include_exhausted:
        criteria |= Q(exhausted=True)
    attempts = Attempt.objects.select_related("inverter").filter(criteria).order_by("scheduled_at", "pk")
    if code:
        attempts = attempts.filter(inverter__code=code)
    return render(request, "bvapp/telemetry.html", {
        "title": title,
        "headers": headers,
        "rows": rows,
        "attempts": [
            (attempt.inverter.code, attempt.phase, attempt.status, attempt.scheduled_at.isoformat(),
             attempt.next_at.isoformat() if attempt.next_at else "", attempt.detail,
             (attempt.recorded_at or attempt.scheduled_at).isoformat())
            for attempt in attempts
        ],
        "code": code,
    })
