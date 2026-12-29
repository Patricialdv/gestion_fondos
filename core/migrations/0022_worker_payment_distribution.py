# Stores the part of completed worker payments allocated to each service operation.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0021_worker_accumulations")]

    operations = [
        migrations.AddField(
            model_name="operation",
            name="worker_payment_deduction_usdt",
            field=models.DecimalField(
                decimal_places=8,
                default=0,
                editable=False,
                max_digits=18,
                verbose_name="Descuento de pagos a trabajadores (USDT)",
            ),
        ),
        migrations.AddField(
            model_name="historicaloperation",
            name="worker_payment_deduction_usdt",
            field=models.DecimalField(
                decimal_places=8,
                default=0,
                editable=False,
                max_digits=18,
                verbose_name="Descuento de pagos a trabajadores (USDT)",
            ),
        ),
    ]
