from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef, Q, Subquery
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from bvapp.forms import InvoiceDeletionForm, InvoiceForm, invoice_example_initial
from bvapp.models import Attempt, Event, Inverter, Invoice, Reading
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
    queryset = (
        Invoice.objects.select_related("plant")
        .defer("pdf_file")
        .filter(deleted_at__isnull=True)
        .annotate(has_pdf=Exists(Invoice.objects.filter(pk=OuterRef("pk"), pdf_file__isnull=False)))
    )
    error = ""
    if period:
        try:
            queryset = queryset.filter(period=parse_period(period))
        except ValueError as exc:
            queryset = queryset.none()
            error = str(exc)
    groups = roles(request)
    return render(request, "bvapp/invoices.html", {
        "invoices": queryset,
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
    invoice = get_object_or_404(Invoice, pk=pk, deleted_at__isnull=True)
    return invoice_form(request, invoice)


def invoice_form(request, invoice=None):
    creating = invoice is None
    initial = invoice_example_initial() if creating and request.method == "GET" else {}
    form = InvoiceForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=invoice,
        initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        values = {field: form.cleaned_data[field] for field in InvoiceForm.Meta.fields}
        if attachment := form.cleaned_data["pdf_file"]:
            values["pdf_file"] = attachment.read()
        try:
            with transaction.atomic():
                if creating:
                    Invoice.objects.create(**values)
                else:
                    if not Invoice.objects.filter(pk=invoice.pk, deleted_at__isnull=True).update(**values):
                        raise Http404("Fatura já excluída.")
        except IntegrityError:
            conflicting = Invoice.objects.filter(
                plant=values["plant"], period=values["period"],
            ).exclude(pk=invoice.pk if invoice else None)
            if not conflicting.exists():
                raise
            form.add_error("period", "Já existe uma fatura para essa usina e período.")
        else:
            messages.success(request, "Fatura cadastrada." if creating else "Fatura atualizada.")
            return redirect("invoices")
    title = "Cadastrar fatura" if creating else "Editar fatura"
    return render(request, "bvapp/invoice_form.html", {
        "form": form, "title": title, "show_example": bool(initial),
    })


@login_required
@require_http_methods(["GET", "POST"])
def invoice_delete(request, pk):
    if not may_delete_invoice(roles(request)):
        return denied(request)
    invoice = get_object_or_404(Invoice, pk=pk, deleted_at__isnull=True)
    form = InvoiceDeletionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        if not Invoice.objects.filter(pk=pk, deleted_at__isnull=True).update(
            deleted_at=timezone.now(), deletion_reason=form.cleaned_data["reason"],
        ):
            raise Http404("Fatura já excluída.")
        messages.success(request, "Fatura excluída.")
        return redirect("invoices")
    return render(request, "bvapp/invoice_delete.html", {"invoice": invoice, "form": form})


@login_required
def invoice_pdf(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk, deleted_at__isnull=True, pdf_file__isnull=False)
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
