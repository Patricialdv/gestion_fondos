# Generated for worker types and USDT accumulations.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0020_alter_transferrate_unique_together_and_more')]

    operations = [
        migrations.AlterField('operation', 'profit_amount', models.DecimalField(blank=True, decimal_places=8, editable=False, max_digits=18, null=True, verbose_name='Ganancia')),
        migrations.AlterField('historicaloperation', 'profit_amount', models.DecimalField(blank=True, decimal_places=8, editable=False, max_digits=18, null=True, verbose_name='Ganancia')),
        migrations.AlterField('person', 'role', models.CharField(choices=[('cliente', 'Cliente'), ('beneficiario', 'Beneficiario'), ('trabajador', 'Trabajador')], max_length=20, verbose_name='Rol')),
        migrations.AlterField('historicalperson', 'role', models.CharField(choices=[('cliente', 'Cliente'), ('beneficiario', 'Beneficiario'), ('trabajador', 'Trabajador')], max_length=20, verbose_name='Rol')),
        migrations.AddField('person', 'worker_type', models.CharField(blank=True, choices=[('gestor', 'Gestor'), ('operador', 'Operador'), ('otros', 'Otros')], max_length=20, null=True, verbose_name='Tipo de trabajador')),
        migrations.AddField('historicalperson', 'worker_type', models.CharField(blank=True, choices=[('gestor', 'Gestor'), ('operador', 'Operador'), ('otros', 'Otros')], max_length=20, null=True, verbose_name='Tipo de trabajador')),
        migrations.AddField('person', 'accumulated_usdt', models.DecimalField(decimal_places=8, default=0, max_digits=18, verbose_name='Acumulado (USDT)')),
        migrations.AddField('historicalperson', 'accumulated_usdt', models.DecimalField(decimal_places=8, default=0, max_digits=18, verbose_name='Acumulado (USDT)')),
        migrations.AddField('operation', 'gestor_payment_amount', models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True, verbose_name='Pago al gestor')),
        migrations.AddField('historicaloperation', 'gestor_payment_amount', models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True, verbose_name='Pago al gestor')),
        migrations.AddField('operation', 'gestor_payment_currency', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='gestor_payments', to='core.currency', verbose_name='Moneda del pago al gestor')),
        migrations.AddField('historicaloperation', 'gestor_payment_currency', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.DO_NOTHING, db_constraint=False, related_name='+', to='core.currency', verbose_name='Moneda del pago al gestor')),
        migrations.AddField('operation', 'gestor_payment_usdt', models.DecimalField(blank=True, decimal_places=8, editable=False, max_digits=18, null=True, verbose_name='Pago al gestor (USDT)')),
        migrations.AddField('historicaloperation', 'gestor_payment_usdt', models.DecimalField(blank=True, decimal_places=8, editable=False, max_digits=18, null=True, verbose_name='Pago al gestor (USDT)')),
        migrations.AddField('topup', 'operator', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='topups_as_operator', to='core.person', verbose_name='Operador')),
        migrations.AddField('historicaltopup', 'operator', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.DO_NOTHING, db_constraint=False, related_name='+', to='core.person', verbose_name='Operador')),
        migrations.AddField('topup', 'operator_payment_currency', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='operator_payments', to='core.currency', verbose_name='Moneda del pago al operador')),
        migrations.AddField('historicaltopup', 'operator_payment_currency', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.DO_NOTHING, db_constraint=False, related_name='+', to='core.currency', verbose_name='Moneda del pago al operador')),
        migrations.AddField('topup', 'operator_payment_usdt', models.DecimalField(blank=True, decimal_places=8, editable=False, max_digits=18, null=True, verbose_name='Pago al operador (USDT)')),
        migrations.AddField('historicaltopup', 'operator_payment_usdt', models.DecimalField(blank=True, decimal_places=8, editable=False, max_digits=18, null=True, verbose_name='Pago al operador (USDT)')),
        migrations.AddField('payment', 'worker', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='worker_payments', to='core.person', verbose_name='Gestor / operador')),
        migrations.AddField('historicalpayment', 'worker', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.DO_NOTHING, db_constraint=False, related_name='+', to='core.person', verbose_name='Gestor / operador')),
        migrations.AddField('payment', 'amount_usdt', models.DecimalField(blank=True, decimal_places=8, max_digits=18, null=True, verbose_name='Equivalente en USDT')),
        migrations.AddField('historicalpayment', 'amount_usdt', models.DecimalField(blank=True, decimal_places=8, max_digits=18, null=True, verbose_name='Equivalente en USDT')),
        migrations.AlterField('payment', 'concept', models.CharField(choices=[('trabajador', 'Pago a gestor / operador'), ('trabajador_tienda', 'Pago a trabajador de tienda'), ('proveedor', 'Pago a proveedor'), ('compra', 'Pago por compra'), ('inversion', 'Pago por inversión'), ('ganancias', 'Pago de ganancias'), ('perdida', 'Pago por pérdida'), ('servicio', 'Pago por servicio'), ('comision', 'Pago de comisión'), ('deuda', 'Pago de deuda'), ('otro', 'Otro')], max_length=30, verbose_name='Concepto')),
        migrations.AlterField('historicalpayment', 'concept', models.CharField(choices=[('trabajador', 'Pago a gestor / operador'), ('trabajador_tienda', 'Pago a trabajador de tienda'), ('proveedor', 'Pago a proveedor'), ('compra', 'Pago por compra'), ('inversion', 'Pago por inversión'), ('ganancias', 'Pago de ganancias'), ('perdida', 'Pago por pérdida'), ('servicio', 'Pago por servicio'), ('comision', 'Pago de comisión'), ('deuda', 'Pago de deuda'), ('otro', 'Otro')], max_length=30, verbose_name='Concepto')),
    ]
