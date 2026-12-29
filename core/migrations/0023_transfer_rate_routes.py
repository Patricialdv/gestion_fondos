from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("core", "0022_worker_payment_distribution")]

    operations = [
        migrations.CreateModel(
            name="TransferRateRoute",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("active", models.BooleanField(default=True, verbose_name="Activa")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("source_fund", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="conversion_routes", to="core.fund", verbose_name="Fondo de origen")),
                ("target_currency", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fund_conversion_routes", to="core.currency", verbose_name="Moneda de destino")),
            ],
            options={"verbose_name": "Ruta de conversión entre fondos", "verbose_name_plural": "Rutas de conversión entre fondos", "ordering": ["source_fund__name", "target_currency__code"]},
        ),
        migrations.CreateModel(
            name="TransferRateRouteStep",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("position", models.PositiveSmallIntegerField()),
                ("rate", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="route_steps", to="core.transferrate")),
                ("route", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="steps", to="core.transferrateroute")),
            ],
            options={"ordering": ["position"]},
        ),
        migrations.AddConstraint(model_name="transferrateroute", constraint=models.UniqueConstraint(fields=("source_fund", "target_currency"), name="unique_fund_conversion_route")),
        migrations.AddConstraint(model_name="transferrateroutestep", constraint=models.UniqueConstraint(fields=("route", "position"), name="unique_route_step_position")),
        migrations.AddConstraint(model_name="transferrateroutestep", constraint=models.UniqueConstraint(fields=("route", "rate"), name="unique_rate_per_route")),
    ]
