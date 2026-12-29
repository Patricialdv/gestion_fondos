from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("core", "0023_transfer_rate_routes")]

    operations = [
        migrations.RemoveConstraint(
            model_name="transferrate",
            name="unique_general_rate",
        ),
        migrations.AddField(
            model_name="transferrate",
            name="fund_type",
            field=models.CharField(
                blank=True,
                choices=[
                    ("efectivo", "Efectivo"),
                    ("tarjeta", "Tarjeta"),
                    ("bolsa", "Bolsa"),
                    ("saldo_movil", "Saldo móvil"),
                    ("wallet", "Wallet / USDT"),
                ],
                max_length=20,
                null=True,
                verbose_name="Modalidad de fondo",
            ),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=("base_currency", "quoted_currency"),
                condition=models.Q(fund__isnull=True, fund_type__isnull=True),
                name="unique_general_rate",
                violation_error_message="Ya existe una tasa general entre esas dos monedas.",
            ),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=("base_currency", "quoted_currency", "fund_type"),
                condition=models.Q(fund__isnull=True, fund_type__isnull=False),
                name="unique_modality_rate",
                violation_error_message="Ya existe una tasa para esa modalidad y esas monedas.",
            ),
        ),
    ]
