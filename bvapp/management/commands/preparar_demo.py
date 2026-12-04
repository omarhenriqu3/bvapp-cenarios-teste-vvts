import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from bvapp.models import Plant
from bvapp.rules import MANAGER, OPERATOR, TECHNICIAN, TREASURER


class Command(BaseCommand):
    help = "Cria usinas e quatro perfis de demonstração em uma base didática."

    def handle(self, *args, **options):
        password = os.getenv("BVAPP_DEMO_PASSWORD")
        if not password:
            raise CommandError("Defina BVAPP_DEMO_PASSWORD para criar os usuários de demonstração.")
        accounts = (
            ("tesoureiro", TREASURER), ("gestor", MANAGER),
            ("operador", OPERATOR), ("tecnico", TECHNICIAN),
        )
        with transaction.atomic():
            for name in ("Solar Alfa", "Solar Beta"):
                Plant.objects.get_or_create(name=name)
            for username, role in accounts:
                group, _ = Group.objects.get_or_create(name=role)
                user, created = get_user_model().objects.get_or_create(username=username)
                if created:
                    user.set_password(password)
                    user.save(update_fields=["password"])
                user.groups.add(group)
        self.stdout.write(self.style.SUCCESS("Usinas e perfis de demonstração disponíveis."))
