from django.db import models


class Plant(models.Model):
    name = models.CharField(max_length=120, unique=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Invoice(models.Model):
    plant = models.ForeignKey(Plant, on_delete=models.PROTECT)
    period = models.DateField()
    injected = models.DecimalField(max_digits=12, decimal_places=2)
    consumed = models.DecimalField(max_digits=12, decimal_places=2)
    credits = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deletion_reason = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ("-period", "plant__name")
        constraints = [
            models.UniqueConstraint(fields=("plant", "period"), name="invoice_plant_period_unique"),
        ]


class Inverter(models.Model):
    code = models.CharField(max_length=100, unique=True)
    plant = models.ForeignKey(Plant, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)
    reading_cycle = models.DateTimeField(null=True)
    reading_due = models.DateTimeField(null=True)
    event_due = models.DateTimeField(null=True)
    retry_count = models.PositiveIntegerField(default=0)


class Reading(models.Model):
    inverter = models.ForeignKey(Inverter, on_delete=models.PROTECT)
    scheduled_at = models.DateTimeField()
    collected_at = models.DateTimeField()
    value = models.DecimalField(max_digits=16, decimal_places=4)
    completed_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("inverter", "scheduled_at"), name="reading_inverter_time_unique"),
        ]


class Event(models.Model):
    inverter = models.ForeignKey(Inverter, on_delete=models.PROTECT)
    occurred_at = models.DateTimeField()
    kind = models.CharField(max_length=100)
    description = models.CharField(max_length=500)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("inverter", "occurred_at", "kind", "description"),
                                    name="event_occurrence_unique"),
        ]


class Attempt(models.Model):
    inverter = models.ForeignKey(Inverter, on_delete=models.PROTECT)
    phase = models.CharField(max_length=12)
    status = models.CharField(max_length=5)
    scheduled_at = models.DateTimeField()
    next_at = models.DateTimeField(null=True, blank=True)
    detail = models.CharField(max_length=240, blank=True)
