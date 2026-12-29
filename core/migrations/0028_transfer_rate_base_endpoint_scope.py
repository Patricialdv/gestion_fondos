from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("core", "0027_transitivity_without_manual_funds")]

    operations = [
        migrations.AddField(
            model_name="transferrate", name="base_fund",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name="rates_as_base_fund", to="core.fund", verbose_name="Fondo del extremo base"),
        ),
        migrations.AddField(
            model_name="transferrate", name="base_fund_type",
            field=models.CharField(blank=True, choices=[("efectivo", "Efectivo"), ("tarjeta", "Tarjeta"),
                ("bolsa", "Bolsa"), ("saldo_movil", "Saldo móvil"), ("wallet", "Wallet / USDT")],
                max_length=20, null=True, verbose_name="Modalidad del extremo base"),
        ),
        migrations.RemoveConstraint(model_name="transferrate", name="unique_general_rate"),
        migrations.RemoveConstraint(model_name="transferrate", name="unique_modality_rate"),
        migrations.RemoveConstraint(model_name="transferrate", name="unique_fund_rate"),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency'), condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=True), name="unique_rate_gg"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'fund_type'), condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=False), name="unique_rate_gm"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'fund'), condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=True, fund__isnull=False, fund_type__isnull=True), name="unique_rate_gf"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'base_fund_type'), condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=False, fund__isnull=True, fund_type__isnull=True), name="unique_rate_mg"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'base_fund_type', 'fund_type'), condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=False, fund__isnull=True, fund_type__isnull=False), name="unique_rate_mm"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'base_fund_type', 'fund'), condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=False, fund__isnull=False, fund_type__isnull=True), name="unique_rate_mf"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'base_fund'), condition=models.Q(base_fund__isnull=False, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=True), name="unique_rate_fg"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'base_fund', 'fund_type'), condition=models.Q(base_fund__isnull=False, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=False), name="unique_rate_fm"),
        ),
        migrations.AddConstraint(
            model_name="transferrate",
            constraint=models.UniqueConstraint(
                fields=('base_currency', 'quoted_currency', 'base_fund', 'fund'), condition=models.Q(base_fund__isnull=False, base_fund_type__isnull=True, fund__isnull=False, fund_type__isnull=True), name="unique_rate_ff"),
        ),
    ]
