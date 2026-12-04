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
    form = InvoiceForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            if not Invoice.objects.filter(plant=form.instance.plant, period=form.instance.period).exists():
                raise
            form.add_error("period", "Já existe uma fatura para essa usina e período.")
        else:
            messages.success(request, "Fatura cadastrada.")
            return redirect("invoices")
    return render(request, "bvapp/invoice_form.html", {"form": form, "title": "Cadastrar fatura"})


@login_required
@require_http_methods(["GET", "POST"])
def invoice_edit(request, pk):
    if not may_write_invoice(roles(request)):
        return denied(request)
    invoice = get_object_or_404(Invoice, pk=pk, deleted_at__isnull=True)
    form = InvoiceForm(request.POST if request.method == "POST" else None, instance=invoice)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                values = {field: form.cleaned_data[field] for field in form.Meta.fields}
                if not Invoice.objects.filter(pk=pk, deleted_at__isnull=True).update(**values):
                    raise Http404("Fatura já excluída.")
        except IntegrityError:
            if not Invoice.objects.filter(plant=invoice.plant, period=invoice.period).exclude(pk=pk).exists():
                raise
            form.add_error("period", "Já existe uma fatura para essa usina e período.")
        else:
            messages.success(request, "Fatura atualizada.")
            return redirect("invoices")
    return render(request, "bvapp/invoice_form.html", {"form": form, "title": "Editar fatura"})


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
    readings = Reading.objects.select_related("inverter", "inverter__plant")
    attempts = Attempt.objects.select_related("inverter").filter(phase="leitura")
    if code:
        readings = readings.filter(inverter__code=code)
        attempts = attempts.filter(inverter__code=code)
    rows = [
        (reading.inverter.code, reading.inverter.plant.name, reading.collected_at.isoformat(),
         format(reading.value.normalize(), "f"), reading.completed_at.isoformat())
        for reading in readings.order_by("collected_at", "pk")
    ]
    attempts_rows = [
        (a.inverter.code, a.phase, a.status, a.scheduled_at.isoformat(), a.next_at.isoformat(), a.detail)
        for a in attempts.order_by("scheduled_at", "pk")
    ]
    return render(request, "bvapp/telemetry.html", {
        "title": "Medições dos inversores",
        "headers": ("Inversor", "Usina", "Coletado em", "Leitura", "Ciclo concluído em"),
        "rows": rows,
        "attempts": attempts_rows,
        "code": code,
    })


def events(request):
    code = request.GET.get("inverter", "").strip()
    events = Event.objects.select_related("inverter", "inverter__plant")
    attempts = Attempt.objects.select_related("inverter").filter(phase__in=("sondagem", "eventos"))
    if code:
        events = events.filter(inverter__code=code)
        attempts = attempts.filter(inverter__code=code)
    rows = [
        (event.inverter.code, event.inverter.plant.name, event.occurred_at.isoformat(), event.kind, event.description)
        for event in events.order_by("occurred_at", "pk")
    ]
    attempts_rows = [
        (a.inverter.code, a.phase, a.status, a.scheduled_at.isoformat(), a.next_at.isoformat(), a.detail)
        for a in attempts.order_by("scheduled_at", "pk")
    ]
    return render(request, "bvapp/telemetry.html", {
        "title": "Eventos dos inversores",
        "headers": ("Inversor", "Usina", "Ocorrido em", "Tipo", "Descrição"),
        "rows": rows,
        "attempts": attempts_rows,
        "code": code,
    })
