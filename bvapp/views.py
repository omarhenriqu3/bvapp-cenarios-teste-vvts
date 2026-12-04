from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from bvapp.forms import InvoiceDeletionForm, InvoiceForm
from bvapp.models import Attempt, Event, Invoice, Reading
from bvapp.rules import may_delete_invoice, may_write_invoice, parse_period


def home(request):
    return render(request, "bvapp/home.html")


def roles(request):
    return set(request.user.groups.values_list("name", flat=True))


def denied(request):
    return render(request, "bvapp/denied.html", status=403)


@login_required
def invoices(request):
    period = request.GET.get("period", "").strip()
    queryset = Invoice.objects.select_related("plant").filter(deleted_at__isnull=True)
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
    form = InvoiceForm(request.POST if request.method == "POST" else None, instance=invoice)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if creating:
                    form.save()
                else:
                    values = {field: form.cleaned_data[field] for field in InvoiceForm.Meta.fields}
                    if not Invoice.objects.filter(pk=invoice.pk, deleted_at__isnull=True).update(**values):
                        raise Http404("Fatura já excluída.")
        except IntegrityError:
            conflicting = Invoice.objects.filter(
                plant=form.instance.plant, period=form.instance.period,
            ).exclude(pk=invoice.pk if invoice else None)
            if not conflicting.exists():
                raise
            form.add_error("period", "Já existe uma fatura para essa usina e período.")
        else:
            messages.success(request, "Fatura cadastrada." if creating else "Fatura atualizada.")
            return redirect("invoices")
    title = "Cadastrar fatura" if creating else "Editar fatura"
    return render(request, "bvapp/invoice_form.html", {"form": form, "title": title})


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


def measurements(request):
    code = request.GET.get("inverter", "").strip()
    readings = Reading.objects.select_related("inverter", "inverter__plant").order_by("collected_at", "pk")
    if code:
        readings = readings.filter(inverter__code=code)
    rows = [
        (reading.inverter.code, reading.inverter.plant.name, reading.collected_at.isoformat(),
         format(reading.value.normalize(), "f"), reading.completed_at.isoformat())
        for reading in readings
    ]
    return render_telemetry(
        request,
        code=code,
        title="Medições dos inversores",
        headers=("Inversor", "Usina", "Coletado em", "Leitura", "Ciclo concluído em"),
        rows=rows,
        phases=("leitura",),
    )


def events(request):
    code = request.GET.get("inverter", "").strip()
    events = Event.objects.select_related("inverter", "inverter__plant").order_by("occurred_at", "pk")
    if code:
        events = events.filter(inverter__code=code)
    rows = [
        (event.inverter.code, event.inverter.plant.name, event.occurred_at.isoformat(), event.kind, event.description)
        for event in events
    ]
    return render_telemetry(
        request,
        code=code,
        title="Eventos dos inversores",
        headers=("Inversor", "Usina", "Ocorrido em", "Tipo", "Descrição"),
        rows=rows,
        phases=("sondagem", "eventos"),
    )


def render_telemetry(request, *, code, title, headers, rows, phases):
    attempts = Attempt.objects.select_related("inverter").filter(phase__in=phases).order_by("scheduled_at", "pk")
    if code:
        attempts = attempts.filter(inverter__code=code)
    return render(request, "bvapp/telemetry.html", {
        "title": title,
        "headers": headers,
        "rows": rows,
        "attempts": [
            (attempt.inverter.code, attempt.phase, attempt.status, attempt.scheduled_at.isoformat(),
             attempt.next_at.isoformat() if attempt.next_at else "", attempt.detail)
            for attempt in attempts
        ],
        "code": code,
    })
