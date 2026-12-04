"""Retira a fatura do ORM e preserva os dados legados para importação voluntária."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("bvapp", "0003_instante_real_das_tentativas")]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[migrations.DeleteModel(name="Invoice")],
        ),
    ]
