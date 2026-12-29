from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0026_cross_fund_transitivity"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="transferrateroute",
            name="unique_fund_pair_transitivity",
        ),
        migrations.AlterField(
            model_name="transferrateroute",
            name="source_fund",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="conversion_routes_from",
                to="core.fund",
                verbose_name="Fondo de origen heredado",
            ),
        ),
        migrations.AlterField(
            model_name="transferrateroute",
            name="target_currency",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="legacy_fund_conversion_routes",
                to="core.currency",
                verbose_name="Moneda de destino antigua",
            ),
        ),
        migrations.AlterModelOptions(
            name="transferrateroute",
            options={
                "ordering": ["-created_at", "pk"],
                "verbose_name": "Transitividad entre tasas",
                "verbose_name_plural": "Transitividad entre tasas",
            },
        ),
    ]
