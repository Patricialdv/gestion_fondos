from datetime import datetime

from django.db import models
from simple_history.models import HistoricalRecords


class Currency(models.Model):
    code = models.CharField(max_length=10, unique=True, verbose_name="Código")
    name = models.CharField(max_length=100, verbose_name="Nombre")
    active = models.BooleanField(default=True, verbose_name="Activa")

    class Meta:
        verbose_name = "Moneda"
        verbose_name_plural = "Monedas"

    def __str__(self):
        return self.code


class Person(models.Model):
    ROLE_CHOICES = [
        ("cliente", "Cliente"),
        ("beneficiario", "Beneficiario"),
        ("trabajador", "Trabajador"),
    ]
    WORKER_TYPE_CHOICES = [
        ("gestor", "Gestor"),
        ("operador", "Operador"),
        ("otros", "Otros"),
    ]

    name = models.CharField(max_length=150, verbose_name="Nombre")
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, verbose_name="Rol")
    worker_type = models.CharField(max_length=20, choices=WORKER_TYPE_CHOICES, null=True, blank=True, verbose_name="Tipo de trabajador")
    accumulated_usdt = models.DecimalField(max_digits=18, decimal_places=8, default=0, verbose_name="Acumulado (USDT)")
    phone = models.CharField(max_length=20, blank=True, verbose_name="Teléfono")
    whatsapp = models.CharField(max_length=20, blank=True, verbose_name="WhatsApp")
    notes = models.TextField(blank=True, verbose_name="Notas")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Persona"
        verbose_name_plural = "Personas"

    def __str__(self):
        if self.role == "trabajador" and self.worker_type:
            return f"{self.name} ({self.get_worker_type_display()})"
        return f"{self.name} ({self.get_role_display()})"


class Provider(models.Model):
    name = models.CharField(max_length=150, verbose_name="Nombre")
    commission_percent = models.DecimalField(max_digits=14, decimal_places=6, default=0, verbose_name="Comisión (%)")

    class Meta:
        verbose_name = "Proveedor"
        verbose_name_plural = "Proveedores"

    def __str__(self):
        return self.name


class Fund(models.Model):
    TYPE_CHOICES = [
        ("efectivo", "Efectivo"),
        ("tarjeta", "Tarjeta"),
        ("bolsa", "Bolsa"),
        ("saldo_movil", "Saldo móvil"),
        ("wallet", "Wallet / USDT"),
    ]

    name = models.CharField(max_length=150, verbose_name="Nombre")
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, verbose_name="Tipo")
    currency = models.ForeignKey(Currency, on_delete=models.PROTECT, verbose_name="Moneda")
    owner = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name="owned_funds", verbose_name="Dueño")
    monthly_cap_in = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Tope mensual de entrada")
    monthly_cap_out = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Tope mensual de salida")
    current_card_number = models.CharField(max_length=50, blank=True, verbose_name="Número de tarjeta actual")
    active = models.BooleanField(default=True, verbose_name="Activo")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Fondo"
        verbose_name_plural = "Fondos"

    def __str__(self):
        return f"{self.name} ({self.get_type_display()})"


class TransferFeeRule(models.Model):
    fund_types = Fund.TYPE_CHOICES
    FEE_TYPE_CHOICES = [("percent", "Porcentaje"), ("fixed", "Fijo")]

    origin_type = models.CharField(max_length=20, choices=fund_types, verbose_name="Tipo de fondo origen")
    destination_type = models.CharField(max_length=20, choices=fund_types, verbose_name="Tipo de fondo destino")
    fee_type = models.CharField(max_length=10, choices=FEE_TYPE_CHOICES, verbose_name="Tipo de comisión")
    fee_value = models.DecimalField(max_digits=14, decimal_places=6, verbose_name="Valor de la comisión")

    class Meta:
        unique_together = ("origin_type", "destination_type")
        verbose_name = "Regla de comisión de traspaso"
        verbose_name_plural = "Reglas de comisión de traspaso"

    def __str__(self):
        return f"{self.origin_type} -> {self.destination_type}: {self.fee_value} ({self.fee_type})"


class Operation(models.Model):
    TYPE_CHOICES = [
        ("remesa_efectivo", "Remesa en Efectivo"),
        ("remesa_transferencia", "Remesa por Transferencia"),
        ("recarga", "Recarga Nacional"),
        ("recarga_internacional", "Recarga Internacional"),
        ("pago", "Pago"),
        ("ingreso", "Ingreso"),
        ("movimiento_interno", "Movimiento Interno"),
        ("compra", "Compra"),
    ]
    STATUS_CHOICES = [
        ("pendiente", "Pendiente"),
        ("en_proceso", "En proceso"),
        ("completada", "Completada"),
        ("cancelada", "Cancelada"),
    ]
    OPERATION_NUMBER_PREFIXES = {
        "remesa_efectivo": "REM-EF",
        "remesa_transferencia": "REM-TR",
        "recarga": "REC-NAC",
        "recarga_internacional": "REC-INT",
        "pago": "PAG",
        "ingreso": "ING",
        "movimiento_interno": "MOV",
        "compra": "COM",
    }

    type = models.CharField(max_length=30, choices=TYPE_CHOICES, verbose_name="Tipo de operación")
    date = models.DateField(verbose_name="Fecha")
    time = models.TimeField(null=True, blank=True, verbose_name="Hora")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pendiente", verbose_name="Estado")
    operation_number = models.CharField(max_length=20, unique=True, null=True, blank=True, editable=False, verbose_name="Número de operación")

    currency_in = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, related_name="operations_in", verbose_name="Moneda de entrada")
    amount_in = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Monto de entrada")
    currency_out = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, related_name="operations_out", verbose_name="Moneda de salida")
    amount_out = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Monto de salida")
    amount_out_converted = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, editable=False, verbose_name="Monto convertido al fondo destino")
    profit_amount = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True, editable=False, verbose_name="Ganancia")
    profit_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, editable=False, related_name="operations_profit", verbose_name="Moneda de la ganancia")
    profit_note = models.CharField(max_length=200, blank=True, editable=False, verbose_name="Nota de la ganancia")
    worker_payment_deduction_usdt = models.DecimalField(max_digits=18, decimal_places=8, default=0, editable=False, verbose_name="Descuento de pagos a trabajadores (USDT)")
    purchase_calc = models.JSONField(null=True, blank=True, editable=False, verbose_name="Cálculo de la tasa de la compra")

    fund_origin = models.ForeignKey(Fund, on_delete=models.PROTECT, null=True, blank=True, related_name="operations_from", verbose_name="Fondo origen")
    fund_destination = models.ForeignKey(Fund, on_delete=models.PROTECT, null=True, blank=True, related_name="operations_to", verbose_name="Fondo destino")

    gestor = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name="operations_managed", verbose_name="Gestor")
    gestor_payment_amount = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Pago al gestor")
    gestor_payment_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, related_name="gestor_payments", verbose_name="Moneda del pago al gestor")
    gestor_payment_usdt = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True, editable=False, verbose_name="Pago al gestor (USDT)")
    created_by = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name="operations_created", verbose_name="Registrado por")

    description = models.TextField(blank=True, verbose_name="Descripción")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Operación"
        verbose_name_plural = "Operaciones"

    def save(self, *args, **kwargs):
        if not self.operation_number:
            prefix = self.OPERATION_NUMBER_PREFIXES.get(self.type, "OP")
            count = Operation.objects.filter(type=self.type).count() + 1
            self.operation_number = f"{prefix}-{count:06d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_type_display()} [{self.get_status_display()}] {self.date}"


class FundMovement(models.Model):
    DIRECTION_CHOICES = [("entrada", "Entrada"), ("salida", "Salida")]

    fund = models.ForeignKey(Fund, on_delete=models.PROTECT, related_name="movements", verbose_name="Fondo")
    operation = models.ForeignKey(Operation, on_delete=models.PROTECT, null=True, blank=True, related_name="fund_movements", verbose_name="Operación")
    direction = models.CharField(max_length=10, choices=DIRECTION_CHOICES, verbose_name="Dirección")
    amount = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Monto")
    date = models.DateField(verbose_name="Fecha")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    class Meta:
        indexes = [models.Index(fields=["fund", "date"])]
        verbose_name = "Movimiento de fondo"
        verbose_name_plural = "Movimientos de fondo"

    def __str__(self):
        return f"{self.get_direction_display()} {self.amount} fondo={self.fund_id}"


class FundPurchase(models.Model):
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT, related_name="purchases", verbose_name="Fondo")
    date = models.DateField(verbose_name="Fecha")
    quantity_acquired = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Cantidad adquirida")
    total_cost = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Costo total")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    class Meta:
        verbose_name = "Compra de fondo"
        verbose_name_plural = "Compras de fondo"

    def __str__(self):
        return f"compra fondo={self.fund_id} cant={self.quantity_acquired} costo={self.total_cost}"


class Remittance(models.Model):
    DESTINATION_TYPE_CHOICES = [("tarjeta", "Tarjeta"), ("wallet", "Wallet")]

    operation = models.OneToOneField(Operation, on_delete=models.CASCADE, related_name="remittance", verbose_name="Operación")
    sender = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name="remittances_sent", verbose_name="Remitente")

    beneficiary_name = models.CharField(max_length=150, blank=True, verbose_name="Nombre del beneficiario")
    beneficiary_phone = models.CharField(max_length=20, blank=True, verbose_name="Teléfono del beneficiario")

    destination_type = models.CharField(max_length=20, choices=DESTINATION_TYPE_CHOICES, blank=True, verbose_name="Tipo de destino")
    card_number = models.CharField(max_length=30, blank=True, verbose_name="Tarjeta de destino")
    wallet_network = models.CharField(max_length=50, blank=True, verbose_name="Red de USDT")
    wallet_address = models.CharField(max_length=150, blank=True, verbose_name="Dirección de wallet")


    observations = models.TextField(blank=True, verbose_name="Notas / Observaciones")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Remesa por transferencia"
        verbose_name_plural = "Remesas por transferencia"

    def __str__(self):
        return f"Remesa transferencia op={self.operation_id}"


class Topup(models.Model):
    operation = models.OneToOneField(Operation, on_delete=models.CASCADE, related_name="topup", verbose_name="Operación")
    client = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="topups_as_client", verbose_name="Cliente")
    phone_number = models.CharField(max_length=20, verbose_name="Número a recargar")
    worker = models.ForeignKey(Person, on_delete=models.PROTECT, null=True, blank=True, related_name="topups_done", verbose_name="Trabajador")

    promotion = models.ForeignKey("Promotion", on_delete=models.SET_NULL, null=True, blank=True, related_name="topups_as_promotion", verbose_name="Promoción")
    bonus = models.ForeignKey("Promotion", on_delete=models.SET_NULL, null=True, blank=True, related_name="topups_as_bonus", verbose_name="Bono")
    predefined_amount = models.ForeignKey("RechargeAmount", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Monto predefinido usado")
    final_amount = models.DecimalField(max_digits=14, decimal_places=4, default=0, verbose_name="Monto final")

    observations = models.TextField(blank=True, verbose_name="Observaciones")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()
    
    operator = models.ForeignKey(Person, on_delete=models.SET_NULL, null=True, blank=True, related_name="topups_as_operator", verbose_name="Operador")
    operator_payment_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, related_name="operator_payments", verbose_name="Moneda del pago al operador")
    operator_payment_amount = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Pago al operador")
    operator_payment_usdt = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True, editable=False, verbose_name="Pago al operador (USDT)")
    # Se conserva el campo antiguo para compatibilidad con registros de prueba; ya no genera movimiento de fondo.
    operator_payment_fund = models.ForeignKey("Fund", on_delete=models.SET_NULL, null=True, blank=True, related_name="topup_operator_payments", verbose_name="Fondo antiguo del pago al operador")

    class Meta:
        verbose_name = "Recarga"
        verbose_name_plural = "Recargas"

    def __str__(self):
        return f"Recarga {self.phone_number} cliente={self.client_id}"

class MonthlyTithe(models.Model):
    period = models.CharField(max_length=7, verbose_name="Período")
    currency = models.ForeignKey(Currency, on_delete=models.PROTECT, verbose_name="Moneda")
    gross_profit = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Ganancia bruta")
    tithe_percent = models.DecimalField(max_digits=14, decimal_places=6, default=10, verbose_name="Porcentaje de diezmo")
    tithe_amount = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Monto del diezmo")
    net_profit = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Ganancia neta")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    class Meta:
        unique_together = ("period", "currency")
        verbose_name = "Diezmo mensual"
        verbose_name_plural = "Diezmos mensuales"

    def __str__(self):
        return f"Diezmo {self.period} {self.currency_id}: {self.tithe_amount}"


class Promotion(models.Model):
    STATUS_CHOICES = [
        ("activa", "Activa"), ("inactiva", "Inactiva"), ("historica", "Histórica"),
    ]
    APPLICABLE_TYPE_CHOICES = [
        ("recarga", "Recarga Nacional"),
        ("recarga_internacional", "Recarga Internacional"),
        ("remesa_efectivo", "Remesa en Efectivo"),
        ("remesa_transferencia", "Remesa por Transferencia"),
    ]

    name = models.CharField(max_length=150, verbose_name="Nombre")
    description = models.TextField(blank=True, verbose_name="Descripción")
    applicable_operation_types = models.CharField(max_length=200, blank=True, default="", verbose_name="Aplica a estas operaciones")

    bonus_amount = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Monto de bono (CUP)")

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="activa", verbose_name="Estado")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creada el")

    class Meta:
        verbose_name = "Promoción / Bono"
        verbose_name_plural = "Promociones / Bonos"

    def get_applicable_types_list(self):
        return [t for t in self.applicable_operation_types.split(",") if t]

    def __str__(self):
        return self.name

class RechargeAmount(models.Model):
    SIDE_CHOICES = [
        ("beneficiario", "Lo que recibe el beneficiario"),
        ("cliente", "Lo que paga el cliente"),
    ]
    APPLICABLE_TYPE_CHOICES = [
        ("recarga", "Recarga Nacional"),
        ("recarga_internacional", "Recarga Internacional"),
        ("remesa_efectivo", "Remesa en Efectivo"),
        ("remesa_transferencia", "Remesa por Transferencia"),
    ]

    amount = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="Monto")
    side = models.CharField(max_length=20, choices=SIDE_CHOICES, verbose_name="Lado")
    applicable_operation_types = models.CharField(max_length=200, blank=True, default="", verbose_name="Aplica a estas operaciones")
    active = models.BooleanField(default=True, verbose_name="Activo")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    class Meta:
        verbose_name = "Monto predefinido"
        verbose_name_plural = "Montos predefinidos"
        ordering = ["amount"]

    def get_applicable_types_list(self):
        return [t for t in self.applicable_operation_types.split(",") if t]

    def __str__(self):
        return f"{self.amount} ({self.get_side_display()})"
class InternationalTopup(models.Model):
    operation = models.OneToOneField(Operation, on_delete=models.CASCADE, related_name="international_topup", verbose_name="Operación")
    client = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="international_topups", verbose_name="Cliente")
    phone_number = models.CharField(max_length=20, verbose_name="Número a recargar")
    country = models.CharField(max_length=50, default="Cuba", editable=False, verbose_name="País")

    promotion = models.ForeignKey("Promotion", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Promoción")
    promotion_name = models.CharField(max_length=150, blank=True, verbose_name="Nombre de la promoción")

    observations = models.TextField(blank=True, verbose_name="Observaciones")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creada el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Recarga internacional"
        verbose_name_plural = "Recargas internacionales"

    def __str__(self):
        return f"Recarga internacional {self.phone_number} cliente={self.client_id}"

class BeneficiaryPhone(models.Model):
    client = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="beneficiary_phones", verbose_name="Cliente")
    phone_number = models.CharField(max_length=20, blank=True, verbose_name="Número de teléfono")
    name = models.CharField(max_length=150, blank=True, verbose_name="Nombre del beneficiario")
    last_name = models.CharField(max_length=150, blank=True, verbose_name="Apellido del beneficiario")
    province = models.ForeignKey("Province", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Provincia")
    municipality = models.ForeignKey("Municipality", on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Municipio")
    address = models.CharField(max_length=255, blank=True, verbose_name="Dirección exacta")
    card_number = models.CharField(max_length=30, blank=True, verbose_name="Tarjeta")
    wallet_network = models.CharField(max_length=50, blank=True, verbose_name="Red de wallet")
    wallet_address = models.CharField(max_length=150, blank=True, verbose_name="Dirección de wallet")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    class Meta:
        verbose_name = "Beneficiario"
        verbose_name_plural = "Beneficiarios"

    def __str__(self):
        return f"{self.name or self.phone_number or self.card_number} (cliente={self.client_id})"
class TransferRate(models.Model):
    """
    1 unidad de base_currency equivale a rate_value de quoted_currency.
    Cada extremo puede ser general, de una modalidad o de un fondo específico.
    """
    base_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="rates_as_base", verbose_name="Moneda base (=1)")
    quoted_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="rates_as_quoted", verbose_name="Moneda cotizada")
    base_fund = models.ForeignKey("Fund", on_delete=models.CASCADE, null=True, blank=True, related_name="rates_as_base_fund", verbose_name="Fondo del extremo base")
    base_fund_type = models.CharField(max_length=20, choices=Fund.TYPE_CHOICES, null=True, blank=True, verbose_name="Modalidad del extremo base")
    fund = models.ForeignKey("Fund", on_delete=models.CASCADE, null=True, blank=True, related_name="rates", verbose_name="Fondo del extremo cotizado")
    fund_type = models.CharField(max_length=20, choices=Fund.TYPE_CHOICES, null=True, blank=True, verbose_name="Modalidad del extremo cotizado")
    rate_value = models.DecimalField(max_digits=20, decimal_places=10, verbose_name="Tasa")
    active = models.BooleanField(default=True, verbose_name="Activa")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creada el")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["base_currency", "quoted_currency"], condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=True), name="unique_rate_gg"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "fund_type"], condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=False), name="unique_rate_gm"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "fund"], condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=True, fund__isnull=False, fund_type__isnull=True), name="unique_rate_gf"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "base_fund_type"], condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=False, fund__isnull=True, fund_type__isnull=True), name="unique_rate_mg"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "base_fund_type", "fund_type"], condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=False, fund__isnull=True, fund_type__isnull=False), name="unique_rate_mm"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "base_fund_type", "fund"], condition=models.Q(base_fund__isnull=True, base_fund_type__isnull=False, fund__isnull=False, fund_type__isnull=True), name="unique_rate_mf"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "base_fund"], condition=models.Q(base_fund__isnull=False, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=True), name="unique_rate_fg"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "base_fund", "fund_type"], condition=models.Q(base_fund__isnull=False, base_fund_type__isnull=True, fund__isnull=True, fund_type__isnull=False), name="unique_rate_fm"),
            models.UniqueConstraint(fields=["base_currency", "quoted_currency", "base_fund", "fund"], condition=models.Q(base_fund__isnull=False, base_fund_type__isnull=True, fund__isnull=False, fund_type__isnull=True), name="unique_rate_ff"),
        ]
        verbose_name = "Tasa de cambio"
        verbose_name_plural = "Tasas de cambio"

    def __str__(self):
        base_scope = self.base_fund.name if self.base_fund_id else (self.get_base_fund_type_display() if self.base_fund_type else "General")
        quoted_scope = self.fund.name if self.fund_id else (self.get_fund_type_display() if self.fund_type else "General")
        return f"1 {self.base_currency.code} [{base_scope}] = {self.rate_value} {self.quoted_currency.code} [{quoted_scope}]"

class TransferRateRoute(models.Model):
    """Secuencia ordenada de tasas. Los fondos y modalidades se deducen de cada tasa."""
    # Estos campos se conservan como opcionales para compatibilidad con rutas
    # creadas en versiones anteriores. El formulario nuevo no los solicita.
    source_fund = models.ForeignKey(Fund, on_delete=models.SET_NULL, null=True, blank=True, related_name="conversion_routes_from", verbose_name="Fondo de origen heredado")
    target_fund = models.ForeignKey(Fund, on_delete=models.SET_NULL, null=True, blank=True, related_name="conversion_routes_to", verbose_name="Fondo de destino heredado")
    target_currency = models.ForeignKey(Currency, on_delete=models.SET_NULL, null=True, blank=True, related_name="legacy_fund_conversion_routes", verbose_name="Moneda de destino antigua")
    active = models.BooleanField(default=True, verbose_name="Activa")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Transitividad entre tasas"
        verbose_name_plural = "Transitividad entre tasas"
        ordering = ["-created_at", "pk"]

    def __str__(self):
        return f"Transitividad #{self.pk}" if self.pk else "Nueva transitividad"


class TransferRateRouteStep(models.Model):
    route = models.ForeignKey(TransferRateRoute, on_delete=models.CASCADE, related_name="steps")
    rate = models.ForeignKey(TransferRate, on_delete=models.PROTECT, related_name="route_steps")
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["route", "position"], name="unique_route_step_position"), models.UniqueConstraint(fields=["route", "rate"], name="unique_rate_per_route")]

    def __str__(self):
        return f"{self.route} · paso {self.position}: {self.rate}"


class Province(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name="Nombre")

    class Meta:
        verbose_name = "Provincia"
        verbose_name_plural = "Provincias"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Municipality(models.Model):
    province = models.ForeignKey(Province, on_delete=models.CASCADE, related_name="municipalities", verbose_name="Provincia")
    name = models.CharField(max_length=100, verbose_name="Nombre")

    class Meta:
        unique_together = ("province", "name")
        verbose_name = "Municipio"
        verbose_name_plural = "Municipios"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.province.name})"


class CashRemittance(models.Model):
    operation = models.OneToOneField(Operation, on_delete=models.CASCADE, related_name="cash_remittance", verbose_name="Operación")
    client = models.ForeignKey(Person, on_delete=models.PROTECT, related_name="cash_remittances", verbose_name="Cliente")

    beneficiary_first_name = models.CharField(max_length=150, verbose_name="Nombre del beneficiario")
    beneficiary_last_name = models.CharField(max_length=150, blank=True, verbose_name="Apellido del beneficiario")
    beneficiary_phone = models.CharField(max_length=20, blank=True, verbose_name="Teléfono del beneficiario")
    beneficiary_province = models.ForeignKey(Province, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Provincia")
    beneficiary_municipality = models.ForeignKey(Municipality, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Municipio")
    beneficiary_address = models.CharField(max_length=255, blank=True, verbose_name="Dirección exacta")

    has_messaging = models.BooleanField(default=False, verbose_name="Incluye mensajería")
    messaging_fund = models.ForeignKey(Fund, on_delete=models.SET_NULL, null=True, blank=True, related_name="cash_remittances_messaging", verbose_name="Fondo de mensajería")
    messaging_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, related_name="cash_remittances_messaging_currency", verbose_name="Moneda de la mensajería")
    messaging_amount = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Cargo de mensajería")
    messaging_amount_converted = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, editable=False, verbose_name="Monto de mensajería convertido")
    delivery_fund = models.ForeignKey(Fund, on_delete=models.SET_NULL, null=True, blank=True, related_name="cash_remittances_delivery", verbose_name="Fondo de costo de entrega")
    delivery_cost = models.DecimalField(max_digits=14, decimal_places=4, null=True, blank=True, verbose_name="Costo real de entrega")
    delivery_cost_note = models.TextField(blank=True, verbose_name="Nota del costo")

    observations = models.TextField(blank=True, verbose_name="Notas / Observaciones")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Remesa en efectivo"
        verbose_name_plural = "Remesas en efectivo"

    def __str__(self):
        return f"Remesa efectivo op={self.operation_id} cliente={self.client_id}"
    
class Payment(models.Model):
    CONCEPT_CHOICES = [
        ("trabajador", "Pago a gestor / operador"),
        ("trabajador_tienda", "Pago a trabajador de tienda"),
        ("proveedor", "Pago a proveedor"),
        ("compra", "Pago por compra"),
        ("inversion", "Pago por inversión"),
        ("ganancias", "Pago de ganancias"),
        ("perdida", "Pago por pérdida"),
        ("servicio", "Pago por servicio"),
        ("comision", "Pago de comisión"),
        ("deuda", "Pago de deuda"),
        ("otro", "Otro"),
    ]

    operation = models.OneToOneField(Operation, on_delete=models.CASCADE, related_name="payment", verbose_name="Operación")

    concept = models.CharField(max_length=30, choices=CONCEPT_CHOICES, verbose_name="Concepto")
    worker = models.ForeignKey(Person, on_delete=models.PROTECT, null=True, blank=True, related_name="worker_payments", verbose_name="Gestor / operador")
    amount_usdt = models.DecimalField(max_digits=18, decimal_places=8, null=True, blank=True, verbose_name="Equivalente en USDT")
    concept_other = models.CharField(max_length=150, blank=True, verbose_name="Especificar concepto")

    beneficiary_name = models.CharField(max_length=150, blank=True, verbose_name="Beneficiario")
    beneficiary_contact = models.CharField(max_length=100, blank=True, verbose_name="Teléfono / WhatsApp del beneficiario")
    beneficiary_note = models.TextField(blank=True, verbose_name="Nota del beneficiario")

    description = models.TextField(verbose_name="Descripción del pago")
    account_number = models.CharField(max_length=50, blank=True, verbose_name="Número de tarjeta / cuenta")
    wallet_network = models.CharField(max_length=50, blank=True, verbose_name="Red")
    wallet_address = models.CharField(max_length=150, blank=True, verbose_name="Dirección de wallet")
    reference = models.CharField(max_length=100, blank=True, verbose_name="Referencia / ID de operación")

    observations = models.TextField(blank=True, verbose_name="Notas / Observaciones")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creado el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Pago"
        verbose_name_plural = "Pagos"

    def __str__(self):
        return f"Pago {self.get_concept_display()} - {self.beneficiary_name or 'sin beneficiario'}"
    
class RateQuote(models.Model):
    """
    Tasa registrada a mano en la calculadora entre dos monedas (X→Y) o entre tres
    (X, Y, Z). Con tres monedas hay tres tasas posibles (X→Y, Y→Z, X→Z): se escriben
    al menos dos y la tercera se calcula sola si no se escribe. Cada tasa escrita
    tiene su margen % para gestores y para clientes (tasa del grupo = tasa x (1 + margen/100)).
    No participa en las conversiones de las operaciones (eso lo hace TransferRate).
    """
    currency_x = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="quotes_as_x", verbose_name="Moneda X")
    currency_y = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="quotes_as_y", verbose_name="Moneda Y")
    rate = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True, verbose_name="Tasa X→Y (1 X = n Y)")
    margin_manager = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name="Margen gestores X→Y (%)")
    margin_client = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name="Margen clientes X→Y (%)")
    currency_z = models.ForeignKey(Currency, on_delete=models.PROTECT, null=True, blank=True, related_name="quotes_as_z", verbose_name="Moneda Z (opcional)")
    rate_yz = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True, verbose_name="Tasa Y→Z (1 Y = n Z)")
    margin_manager_yz = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name="Margen gestores Y→Z (%)")
    margin_client_yz = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name="Margen clientes Y→Z (%)")
    rate_xz = models.DecimalField(max_digits=14, decimal_places=6, null=True, blank=True, verbose_name="Tasa X→Z (1 X = n Z)")
    margin_manager_xz = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name="Margen gestores X→Z (%)")
    margin_client_xz = models.DecimalField(max_digits=10, decimal_places=6, default=0, verbose_name="Margen clientes X→Z (%)")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Creada el")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Actualizada el")

    history = HistoricalRecords()

    class Meta:
        verbose_name = "Tasa de la calculadora"
        verbose_name_plural = "Tasas de la calculadora"
        ordering = ["currency_x__code", "currency_y__code", "id"]

    def __str__(self):
        x, y = self.currency_x.code, self.currency_y.code
        parts = []
        if self.rate is not None:
            parts.append(f"1 {x} = {self.rate} {y}")
        if self.currency_z_id:
            z = self.currency_z.code
            if self.rate_yz is not None:
                parts.append(f"1 {y} = {self.rate_yz} {z}")
            if self.rate_xz is not None:
                parts.append(f"1 {x} = {self.rate_xz} {z}")
        return " · ".join(parts) or f"{x} / {y}"
    
