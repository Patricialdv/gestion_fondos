from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("core", "0025_merge_20261208_1337")]

    operations = [
        migrations.RemoveConstraint(
            model_name="transferrateroute",
            name="unique_fund_conversion_route",
        ),
        migrations.AlterField(
            model_name="transferrateroute",
            name="source_fund",
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="conversion_routes_from", to="core.fund", verbose_name="Fondo de origen"),
        ),
        migrations.AlterField(
            model_name="transferrateroute",
            name="target_currency",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="legacy_fund_conversion_routes", to="core.currency", verbose_name="Moneda de destino antigua"),
        ),
        migrations.AddField(
            model_name="transferrateroute",
            name="target_fund",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name="conversion_routes_to", to="core.fund", verbose_name="Fondo de destino"),
        ),
        migrations.AlterModelOptions(
            name="transferrateroute",
            options={"ordering": ["source_fund__name", "target_fund__name"], "verbose_name": "Transitividad entre tasas", "verbose_name_plural": "Transitividad entre tasas"},
        ),
        migrations.AddConstraint(
            model_name="transferrateroute",
            constraint=models.UniqueConstraint(condition=models.Q(target_fund__isnull=False), fields=("source_fund", "target_fund"), name="unique_fund_pair_transitivity"),
        ),
    ]
