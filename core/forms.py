import json
from django import forms

from core.models import (
    Operation, Remittance, Topup, Payment,
    RechargeAmount, Promotion, Person,
    InternationalTopup,
    Currency, Fund, BeneficiaryPhone, TransferRate, TransferRateRoute, TransferRateRouteStep,
    Province, Municipality, CashRemittance, RateQuote,
)

from core.beneficiaries import (
    FIELD_LABELS, OPERATION_DATA_FIELDS, duplicate_name_exists, find_beneficiary, has_value, required_fields,
)


def _eligible_workers(worker_types=None):
    qs = Person.objects.filter(role="trabajador")
    return qs.filter(worker_type__in=worker_types) if worker_types else qs



class ClientAutoCreateMixin(forms.Form):
    client_name = forms.CharField(
        label="Cliente",
        widget=forms.TextInput(attrs={"list": "existing-clients-list", "autocomplete": "off"}),
    )
    client_whatsapp = forms.CharField(label="WhatsApp del cliente", required=False)
    client_phone = forms.CharField(label="Teléfono del cliente", required=False)
    client_id = forms.CharField(required=False, widget=forms.HiddenInput())

    def resolve_client(self):
        client_id = self.cleaned_data.get("client_id")
        name = self.cleaned_data.get("client_name", "").strip()
        whatsapp = self.cleaned_data.get("client_whatsapp", "").strip()
        phone = self.cleaned_data.get("client_phone", "").strip()

        if client_id:
            try:
                existing = Person.objects.get(pk=client_id, role="cliente")
                if existing.name.strip().lower() == name.lower():
                    return existing
            except (Person.DoesNotExist, ValueError):
                pass

        return Person.objects.create(role="cliente", name=name, whatsapp=whatsapp, phone=phone)



class FundCapacityFilterMixin:
    def _filter_fund_field(self, field_name, direction):
        if field_name not in self.fields:
            return
        from django.utils import timezone
        from core.services import get_remaining_capacity

        period = timezone.now().strftime("%Y-%m")
        valid_ids = []
        for fund in self.fields[field_name].queryset:
            cap = get_remaining_capacity(fund, period)
            remaining = cap["remaining_out"] if direction == "salida" else cap["remaining_in"]
            if remaining is None or remaining > 0:
                valid_ids.append(fund.id)

        current_id = getattr(self.instance, f"{field_name}_id", None) if getattr(self, "instance", None) else None
        if current_id and current_id not in valid_ids:
            valid_ids.append(current_id)

        self.fields[field_name].queryset = self.fields[field_name].queryset.filter(id__in=valid_ids)


class DefaultDateTimeMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from django.utils import timezone
        if not self.initial.get("date"):
            self.initial["date"] = timezone.now().date()
        if not self.initial.get("time"):
            self.initial["time"] = timezone.now().time()


class RemesaOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )
    gestor = forms.ModelChoiceField(queryset=_eligible_workers(["gestor"]), required=False, label="Gestor")
    gestor_payment_amount = forms.DecimalField(label="Pago al gestor", required=False, max_digits=14, decimal_places=4)
    gestor_payment_currency = forms.ModelChoiceField(queryset=Currency.objects.filter(active=True), required=False, label="Moneda del pago al gestor")
    currency_out = forms.ModelChoiceField(
        queryset=Currency.objects.filter(active=True),
        label="Moneda del pago",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "amount_in", "fund_destination", "currency_out", "amount_out", "gestor", "gestor_payment_amount", "gestor_payment_currency", "created_by", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale (beneficiario)",
            "amount_in": "Monto que recibe el beneficiario",
            "fund_destination": "Fondo que recibe el pago (cliente)",
            "amount_out": "Monto pagado por el cliente",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_origin", "salida")
        self._filter_fund_field("fund_destination", "entrada")


class RemesaEfectivoOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    gestor = forms.ModelChoiceField(queryset=_eligible_workers(["gestor"]), required=False, label="Gestor")
    gestor_payment_amount = forms.DecimalField(label="Pago al gestor", required=False, max_digits=14, decimal_places=4)
    gestor_payment_currency = forms.ModelChoiceField(queryset=Currency.objects.filter(active=True), required=False, label="Moneda del pago al gestor")
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )
    currency_out = forms.ModelChoiceField(
        queryset=Currency.objects.filter(active=True),
        label="Moneda del pago",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "amount_in", "fund_destination", "currency_out", "amount_out", "gestor", "gestor_payment_amount", "gestor_payment_currency", "created_by"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale la remesa (beneficiario)",
            "amount_in": "Monto que recibe el beneficiario",
            "fund_destination": "Fondo que recibe el pago (cliente)",
            "amount_out": "Monto pagado por el cliente",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_origin", "salida")
        self._filter_fund_field("fund_destination", "entrada")

class RecargaOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    gestor = forms.ModelChoiceField(queryset=_eligible_workers(["gestor"]), required=False, label="Gestor")
    gestor_payment_amount = forms.DecimalField(label="Pago al gestor", required=False, max_digits=14, decimal_places=4)
    gestor_payment_currency = forms.ModelChoiceField(queryset=Currency.objects.filter(active=True), required=False, label="Moneda del pago al gestor")
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )
    currency_out = forms.ModelChoiceField(
        queryset=Currency.objects.filter(active=True),
        label="Moneda del pago",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "fund_destination", "currency_out", "amount_out", "gestor", "gestor_payment_amount", "gestor_payment_currency", "created_by"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale la recarga (beneficiario)",
            "fund_destination": "Fondo que recibe el pago (cliente)",
            "amount_out": "Monto pagado por el cliente",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_origin", "salida")
        self._filter_fund_field("fund_destination", "entrada")
        self.fields["fund_origin"].queryset = self.fields["fund_origin"].queryset.filter(type="saldo_movil")


class RecargaInternacionalOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    gestor = forms.ModelChoiceField(queryset=_eligible_workers(["gestor"]), required=False, label="Gestor")
    gestor_payment_amount = forms.DecimalField(label="Pago al gestor", required=False, max_digits=14, decimal_places=4)
    gestor_payment_currency = forms.ModelChoiceField(queryset=Currency.objects.filter(active=True), required=False, label="Moneda del pago al gestor")
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )
    currency_out = forms.ModelChoiceField(
        queryset=Currency.objects.filter(active=True),
        label="Moneda del pago",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "amount_in", "fund_destination", "currency_out", "amount_out", "gestor", "gestor_payment_amount", "gestor_payment_currency", "created_by"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale la recarga (beneficiario)",
            "amount_in": "Monto a recargar",
            "fund_destination": "Fondo que recibe el pago (cliente)",
            "amount_out": "Pago por la recarga",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_origin", "salida")
        self._filter_fund_field("fund_destination", "entrada")


class PagoOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    amount_in = forms.DecimalField(label="Cantidad en la moneda del fondo", required=False, max_digits=14, decimal_places=4)
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "amount_in", "created_by"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale el pago",
            "amount_in": "Monto",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_origin", "salida")


class PaymentDetailForm(forms.ModelForm):
    worker = forms.ModelChoiceField(queryset=_eligible_workers(["gestor", "operador"]), required=False, label="Gestor / operador")
    amount_usdt = forms.DecimalField(label="Equivalente en USDT", required=False, max_digits=18, decimal_places=8)

    class Meta:
        model = Payment
        fields = [
            "concept", "concept_other", "worker", "amount_usdt",
            "beneficiary_name", "beneficiary_contact", "beneficiary_note",
            "description",
            "account_number", "wallet_network", "wallet_address", "reference",
            "observations",
        ]

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("concept") != "trabajador":
            cleaned["worker"] = None
            cleaned["amount_usdt"] = None
        return cleaned


class IngresoOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_destination", "amount_out", "created_by", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_destination": "Fondo al que entra el dinero",
            "amount_out": "Monto",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_destination", "entrada")


class MovimientoInternoOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "amount_in", "fund_destination", "amount_out", "created_by", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale",
            "amount_in": "Monto que sale",
            "fund_destination": "Fondo al que entra",
            "amount_out": "Monto que entra",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_fund_field("fund_origin", "salida")
        self._filter_fund_field("fund_destination", "entrada")
        

class CompraOperationForm(DefaultDateTimeMixin, FundCapacityFilterMixin, forms.ModelForm):
    RATE_SCOPE_CHOICES = [
        ("fondo", "Fondo específico"),
        ("modalidad", "Modalidad del fondo"),
        ("general", "Solo moneda (general)"),
    ]
    rate_base_scope = forms.ChoiceField(label="Ámbito de la moneda base", choices=RATE_SCOPE_CHOICES, initial="fondo")
    rate_quoted_scope = forms.ChoiceField(label="Ámbito de la moneda cotizada", choices=RATE_SCOPE_CHOICES, initial="fondo")
    created_by = forms.ModelChoiceField(
        queryset=Person.objects.filter(role="trabajador"),
        label="Registrado por",
    )

    class Meta:
        model = Operation
        fields = ["date", "time", "status", "fund_origin", "amount_in", "fund_destination", "amount_out", "created_by", "description"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}),
        }
        labels = {
            "fund_origin": "Fondo del que sale (lo que pagas)",
            "amount_in": "Monto que sale",
            "fund_destination": "Fondo al que entra (lo que compras)",
            "amount_out": "Monto que entra",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("fund_origin", "fund_destination", "amount_in", "amount_out"):
            self.fields[name].required = True
        self._filter_fund_field("fund_origin", "salida")
        self._filter_fund_field("fund_destination", "entrada")
        saved_scope = (getattr(self.instance, "purchase_calc", None) or {}).get("scope", {}) if self.instance and self.instance.pk else {}
        for field in ("rate_base_scope", "rate_quoted_scope"):
            if not self.is_bound and saved_scope.get(field):
                self.initial[field] = saved_scope[field]

    def clean(self):
        cleaned = super().clean()
        for name, label in (("amount_in", "El monto que sale"), ("amount_out", "El monto que entra")):
            value = cleaned.get(name)
            if value is not None and value <= 0:
                self.add_error(name, f"{label} debe ser mayor que 0.")
        origin, dest = cleaned.get("fund_origin"), cleaned.get("fund_destination")
        if origin and dest and origin.pk == dest.pk:
            self.add_error("fund_destination", "Elige dos fondos distintos.")
        return cleaned


class EmptyDetailForm(forms.Form):
    pass


class RechargeAmountForm(forms.ModelForm):
    applicable_operation_types = forms.MultipleChoiceField(
        choices=RechargeAmount.APPLICABLE_TYPE_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        label="Aplica a estas operaciones",
        required=False,
    )

    class Meta:
        model = RechargeAmount
        fields = ["amount", "side", "applicable_operation_types", "active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["applicable_operation_types"].initial = self.instance.get_applicable_types_list()

    def save(self, commit=True):
        instance = super().save(commit=False)
        selected = self.cleaned_data.get("applicable_operation_types", [])
        instance.applicable_operation_types = ("," + ",".join(selected) + ",") if selected else ""
        if commit:
            instance.save()
        return instance


class PromotionForm(forms.ModelForm):
    applicable_operation_types = forms.MultipleChoiceField(
        choices=Promotion.APPLICABLE_TYPE_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        label="Aplica a estas operaciones",
        required=False,
    )

    class Meta:
        model = Promotion
        fields = ["name", "description", "applicable_operation_types", "bonus_amount", "status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["applicable_operation_types"].initial = self.instance.get_applicable_types_list()

    def save(self, commit=True):
        instance = super().save(commit=False)
        selected = self.cleaned_data.get("applicable_operation_types", [])
        instance.applicable_operation_types = ("," + ",".join(selected) + ",") if selected else ""
        if commit:
            instance.save()
        return instance


class CurrencyForm(forms.ModelForm):
    class Meta:
        model = Currency
        fields = ["code", "name", "active"]


class FundForm(forms.ModelForm):
    class Meta:
        model = Fund
        fields = ["name", "type", "currency", "owner", "monthly_cap_in", "monthly_cap_out", "current_card_number", "active"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Currency.objects.filter(active=True)
        if self.instance and self.instance.pk and self.instance.currency_id:
            qs = qs | Currency.objects.filter(pk=self.instance.currency_id)
        self.fields["currency"].queryset = qs.distinct()
        # El dueño de un fondo debe ser un trabajador, nunca un cliente.
        owners = Person.objects.filter(role="trabajador")
        if self.instance and self.instance.pk and self.instance.owner_id:
            owners = owners | Person.objects.filter(pk=self.instance.owner_id)
        self.fields["owner"].queryset = owners.distinct()


class TransferRateForm(forms.ModelForm):
    class Meta:
        model = TransferRate
        fields = [
            "base_fund", "base_fund_type", "base_currency",
            "fund", "fund_type", "quoted_currency",
            "rate_value", "active",
        ]
        labels = {
            "base_fund": "Fondo específico del extremo base (opcional)",
            "base_fund_type": "Modalidad del extremo base (opcional)",
            "base_currency": "Moneda base (obligatoria si no eliges fondo)",
            "fund": "Fondo específico del extremo cotizado (opcional)",
            "fund_type": "Modalidad del extremo cotizado (opcional)",
            "quoted_currency": "Moneda cotizada (obligatoria si no eliges fondo)",
            "rate_value": "Tasa (1 base = n cotizada)",
            "active": "Activa",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        currencies = Currency.objects.filter(active=True)
        funds = Fund.objects.filter(active=True)
        if self.instance and self.instance.pk:
            currencies = currencies | Currency.objects.filter(pk__in=[
                self.instance.base_currency_id, self.instance.quoted_currency_id
            ])
            funds = funds | Fund.objects.filter(pk__in=[
                self.instance.base_fund_id, self.instance.fund_id
            ])

        for name in ("base_currency", "quoted_currency"):
            self.fields[name].queryset = currencies.distinct()
            # La moneda puede quedar vacía en el navegador cuando hay un fondo.
            # clean() obtiene internamente la moneda real a partir del fondo.
            self.fields[name].required = False

        for name in ("base_fund", "fund"):
            self.fields[name].queryset = funds.distinct()
            self.fields[name].required = False

        for name in ("base_fund_type", "fund_type"):
            self.fields[name].required = False
            self.fields[name].choices = [("", "---------")] + list(Fund.TYPE_CHOICES)

        self.fields["base_fund"].help_text = (
            "Si eliges un fondo, se bloquean la moneda y la modalidad de este extremo. "
            "La moneda se obtiene internamente del fondo y no se muestra en el formulario."
        )
        self.fields["base_fund_type"].help_text = (
            "Opcional. Si eliges una modalidad, el fondo queda deshabilitado; "
            "también debes seleccionar la moneda."
        )
        self.fields["base_currency"].help_text = (
            "Selecciona una moneda si no has elegido un fondo específico."
        )
        self.fields["fund"].help_text = (
            "Si eliges un fondo, se bloquean la moneda y la modalidad de este extremo. "
            "La moneda se obtiene internamente del fondo y no se muestra en el formulario."
        )
        self.fields["fund_type"].help_text = (
            "Opcional. Si eliges una modalidad, el fondo queda deshabilitado; "
            "también debes seleccionar la moneda."
        )
        self.fields["quoted_currency"].help_text = (
            "Selecciona una moneda si no has elegido un fondo específico."
        )

    def clean(self):
        cleaned = super().clean()
        base_fund = cleaned.get("base_fund")
        base_type = cleaned.get("base_fund_type") or None
        quoted_fund = cleaned.get("fund")
        quoted_type = cleaned.get("fund_type") or None
        base = cleaned.get("base_currency")
        quoted = cleaned.get("quoted_currency")

        if base_fund and base_type:
            self.add_error(
                "base_fund_type",
                "Elige un fondo específico o una modalidad para el extremo base, no ambos.",
            )
        if quoted_fund and quoted_type:
            self.add_error(
                "fund_type",
                "Elige un fondo específico o una modalidad para el extremo cotizado, no ambos.",
            )

        if base_fund:
            # El navegador deja la moneda vacía y deshabilitada. Se deriva
            # exclusivamente en el servidor para guardar la relación correcta.
            base = base_fund.currency
            cleaned["base_currency"] = base
            cleaned["base_fund_type"] = None
        if quoted_fund:
            quoted = quoted_fund.currency
            cleaned["quoted_currency"] = quoted
            cleaned["fund_type"] = None

        if not base:
            self.add_error("base_currency", "Elige la moneda base o un fondo específico.")
        if not quoted:
            self.add_error("quoted_currency", "Elige la moneda cotizada o un fondo específico.")

        rate = cleaned.get("rate_value")
        if rate is not None and rate <= 0:
            self.add_error("rate_value", "La tasa debe ser mayor que 0.")
        if base and quoted and base.pk == quoted.pk:
            raise forms.ValidationError("La moneda base y la cotizada deben ser distintas.")

        cleaned["base_fund_type"] = base_type if not base_fund else None
        cleaned["fund_type"] = quoted_type if not quoted_fund else None
        return cleaned


class TransferRateRouteForm(forms.ModelForm):
    """Permite enlazar tasas en orden y validar moneda y ámbito intermedio."""
    MAX_STEPS = 20

    class Meta:
        model = TransferRateRoute
        fields = ["active"]
        labels = {"active": "Transitividad activa"}

    @staticmethod
    def _endpoint_descriptor(rate, side):
        fund = rate.base_fund if side == "base" else rate.fund
        modality = rate.base_fund_type if side == "base" else rate.fund_type
        if fund:
            return ("fund", fund.pk, fund.type)
        if modality:
            return ("type", modality, None)
        return ("general", None, None)

    @staticmethod
    def _compatible_scopes(left, right):
        if left[0] == "general" or right[0] == "general":
            return True
        if left[0] == "fund" and right[0] == "fund":
            return left[1] == right[1]
        if left[0] == "fund" and right[0] == "type":
            return left[2] == right[1]
        if left[0] == "type" and right[0] == "fund":
            return right[2] == left[1]
        return left[1] == right[1]

    @staticmethod
    def _initial_side(rate):
        # Si hay un ámbito concreto en el extremo base, la ruta comienza allí.
        # Si solo el extremo cotizado tiene ámbito, la primera tasa se recorre
        # en sentido inverso. Las tasas totalmente generales comienzan en base.
        if rate.base_fund_id or rate.base_fund_type:
            return "base"
        if rate.fund_id or rate.fund_type:
            return "quoted"
        return "base"

    @staticmethod
    def _oriented_sides(rate, current_currency_id):
        if rate.base_currency_id == current_currency_id:
            return "base", "quoted", rate.quoted_currency_id
        if rate.quoted_currency_id == current_currency_id:
            return "quoted", "base", rate.base_currency_id
        return None, None, None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        rates = TransferRate.objects.filter(active=True, rate_value__gt=0).select_related(
            "fund", "fund__currency", "base_fund", "base_fund__currency",
            "base_currency", "quoted_currency"
        ).order_by(
            "base_currency__code", "quoted_currency__code",
            "base_fund__name", "fund__name", "base_fund_type", "fund_type",
        )

        def scope_label(rate, base=True):
            fund = rate.base_fund if base else rate.fund
            modality = rate.base_fund_type if base else rate.fund_type
            if fund:
                return f"Fondo: {fund.name}"
            if modality:
                return dict(Fund.TYPE_CHOICES).get(modality, modality)
            return "General"

        self.rate_choices = [("", "---------")] + [
            (
                str(rate.pk),
                f"{rate.base_currency.code} [{scope_label(rate, True)}] → "
                f"{rate.quoted_currency.code} [{scope_label(rate, False)}] | "
                f"1 {rate.base_currency.code} = {rate.rate_value} {rate.quoted_currency.code}",
            )
            for rate in rates
        ]
        existing = (
            list(self.instance.steps.select_related("rate").order_by("position"))
            if self.instance.pk else []
        )
        for index in range(1, self.MAX_STEPS + 1):
            self.fields[f"step_{index}"] = forms.ChoiceField(
                label=f"Paso {index}",
                choices=self.rate_choices,
                required=(index == 1),
            )
            if len(existing) >= index:
                self.initial[f"step_{index}"] = str(existing[index - 1].rate_id)

    def _selected_rates(self, cleaned):
        selected = []
        blank_seen = False
        rate_map = {
            str(rate.pk): rate
            for rate in TransferRate.objects.filter(active=True, rate_value__gt=0).select_related(
                "fund", "fund__currency", "base_fund", "base_fund__currency",
                "base_currency", "quoted_currency",
            )
        }
        for index in range(1, self.MAX_STEPS + 1):
            value = cleaned.get(f"step_{index}")
            if not value:
                blank_seen = True
                continue
            if blank_seen:
                self.add_error(
                    f"step_{index}",
                    "No puedes dejar un paso vacío entre dos tasas.",
                )
                continue
            rate = rate_map.get(value)
            if rate:
                selected.append(rate)
        return selected

    @staticmethod
    def _scope_specificity(descriptor):
        # Para elegir de forma estable el extremo inicial, se prioriza el
        # ámbito más concreto: fondo, modalidad y, por último, general.
        return {"fund": 2, "type": 1, "general": 0}[descriptor[0]]

    def _oriented_chain_in_order(self, selected):
        """Diagnóstico auxiliar que conserva el orden introducido por el usuario."""
        if not selected:
            return None

        first = selected[0]
        first_side = self._initial_side(first)
        current = first.base_currency_id if first_side == "base" else first.quoted_currency_id
        previous_desc = None
        oriented = []

        for index, rate in enumerate(selected):
            if index == 0:
                from_side = first_side
                to_side = "quoted" if from_side == "base" else "base"
                next_id = rate.quoted_currency_id if from_side == "base" else rate.base_currency_id
            else:
                from_side, to_side, next_id = self._oriented_sides(rate, current)
                if from_side is None:
                    return {"error_index": index + 1, "currency_id": current}

            from_desc = self._endpoint_descriptor(rate, from_side)
            to_desc = self._endpoint_descriptor(rate, to_side)
            if index and not self._compatible_scopes(previous_desc, from_desc):
                return {"scope_error_index": index + 1, "currency_id": current}

            oriented.append((rate, from_side, to_side, current, next_id))
            previous_desc = to_desc
            current = next_id

        return {"steps": oriented, "start_currency_id": oriented[0][3], "end_currency_id": current}

    def _oriented_chain(self, selected):
        """Encuentra una cadena que use todas las tasas, sin depender del orden
        de selección. Cada tasa se puede recorrer en cualquiera de los sentidos.
        """
        if not selected:
            return None

        # Cada tasa aparece una sola vez en la cadena. Ordenar por PK hace que
        # el resultado sea reproducible y no dependa del orden de los campos.
        rates = sorted(selected, key=lambda item: item.pk)
        candidates = {}
        starts = []
        for index, rate in enumerate(rates):
            for from_side, to_side, from_currency_id, to_currency_id in (
                ("base", "quoted", rate.base_currency_id, rate.quoted_currency_id),
                ("quoted", "base", rate.quoted_currency_id, rate.base_currency_id),
            ):
                from_desc = self._endpoint_descriptor(rate, from_side)
                to_desc = self._endpoint_descriptor(rate, to_side)
                item = (index, rate, from_side, to_side, to_currency_id, from_desc, to_desc)
                candidates.setdefault(from_currency_id, []).append(item)
                starts.append(item)

        # Se prueban primero los extremos más específicos. En caso de empate,
        # el orden por PK y sentido hace que la elección sea determinista.
        starts.sort(key=lambda item: (
            -self._scope_specificity(item[5]), item[1].pk, item[2]
        ))
        for items in candidates.values():
            items.sort(key=lambda item: (item[1].pk, item[2]))

        failed = set()
        full_mask = (1 << len(rates)) - 1

        def search(current_currency_id, previous_desc, used_mask, path):
            if used_mask == full_mask:
                return path

            state = (current_currency_id, previous_desc, used_mask)
            if state in failed:
                return None

            for item in candidates.get(current_currency_id, []):
                index, rate, from_side, to_side, next_currency_id, from_desc, to_desc = item
                bit = 1 << index
                if used_mask & bit:
                    continue
                if previous_desc is not None and not self._compatible_scopes(previous_desc, from_desc):
                    continue

                step = (rate, from_side, to_side, current_currency_id, next_currency_id)
                result = search(
                    next_currency_id,
                    to_desc,
                    used_mask | bit,
                    path + [step],
                )
                if result is not None:
                    return result

            failed.add(state)
            return None

        for first in starts:
            index, rate, from_side, to_side, next_currency_id, from_desc, to_desc = first
            path = search(
                next_currency_id,
                to_desc,
                1 << index,
                [(rate, from_side, to_side, rate.base_currency_id if from_side == "base" else rate.quoted_currency_id, next_currency_id)],
            )
            if path is not None:
                return {
                    "steps": path,
                    "start_currency_id": path[0][3],
                    "end_currency_id": path[-1][4],
                }

        return None

    def clean(self):
        cleaned = super().clean()
        selected = self._selected_rates(cleaned)
        if not selected:
            self.add_error("step_1", "Selecciona al menos una tasa.")
            return cleaned

        if len({rate.pk for rate in selected}) != len(selected):
            self.add_error(None, "No puedes seleccionar la misma tasa más de una vez.")
            return cleaned

        chain = self._oriented_chain(selected)
        if chain is None:
            # Si el orden escrito por el usuario permite identificar el primer
            # punto de ruptura, se conserva un mensaje específico en ese campo.
            diagnostic = self._oriented_chain_in_order(selected)
            if diagnostic and diagnostic.get("error_index"):
                current_code = (
                    Currency.objects.filter(pk=diagnostic["currency_id"])
                    .values_list("code", flat=True).first() or "desconocida"
                )
                self.add_error(
                    f"step_{diagnostic['error_index']}",
                    f"No se encontró una cadena que conecte todas las tasas. "
                    f"La moneda esperada en ese punto era {current_code}. "
                    "Comprueba también si las tasas seleccionadas pertenecen a ámbitos compatibles.",
                )
            elif diagnostic and diagnostic.get("scope_error_index"):
                current_code = (
                    Currency.objects.filter(pk=diagnostic["currency_id"])
                    .values_list("code", flat=True).first() or "desconocida"
                )
                self.add_error(
                    f"step_{diagnostic['scope_error_index']}",
                    f"La moneda {current_code} coincide, pero los ámbitos intermedios no son compatibles.",
                )
            else:
                self.add_error(
                    None,
                    "No existe una cadena que utilice todas las tasas seleccionadas. "
                    "Comprueba las monedas y la compatibilidad de fondos y modalidades.",
                )
        return cleaned

    def save(self, commit=True):
        route = super().save(commit=commit)
        if commit:
            route.steps.all().delete()
            selected = self._selected_rates(self.cleaned_data)
            chain = self._oriented_chain(selected)
            ordered_steps = chain["steps"] if chain else []

            # Se persiste el orden descubierto por el algoritmo, no el orden
            # arbitrario en que las tasas fueron seleccionadas en el formulario.
            for position, step in enumerate(ordered_steps, 1):
                rate = step[0]
                TransferRateRouteStep.objects.create(
                    route=route,
                    rate=rate,
                    position=position,
                )

            # Estos campos son metadatos heredados. Se derivan de los extremos
            # reales de la cadena orientada, nunca de un fondo intermedio.
            if ordered_steps:
                first_rate, first_from, _, _, _ = ordered_steps[0]
                last_rate, _, last_to, _, _ = ordered_steps[-1]
                route.source_fund = (
                    first_rate.base_fund if first_from == "base" else first_rate.fund
                )
                route.target_fund = (
                    last_rate.base_fund if last_to == "base" else last_rate.fund
                )
                route.target_currency = None
                route.save(update_fields=[
                    "source_fund", "target_fund", "target_currency"
                ])
        return route


class ProvinceForm(forms.ModelForm):
    class Meta:
        model = Province
        fields = ["name"]


class MunicipalityForm(forms.ModelForm):
    class Meta:
        model = Municipality
        fields = ["province", "name"]


class ClientForm(forms.ModelForm):
    class Meta:
        model = Person
        fields = ["name", "phone", "whatsapp", "notes"]


class WorkerForm(forms.ModelForm):
    worker_type = forms.ChoiceField(choices=Person.WORKER_TYPE_CHOICES, label="Tipo de trabajador")

    class Meta:
        model = Person
        fields = ["name", "worker_type", "phone", "whatsapp", "notes"]

class RateQuoteForm(forms.ModelForm):
    class Meta:
        model = RateQuote
        fields = [
            "currency_x", "currency_y", "rate", "margin_manager", "margin_client",
            "currency_z", "rate_yz", "margin_manager_yz", "margin_client_yz",
            "rate_xz", "margin_manager_xz", "margin_client_xz",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        qs = Currency.objects.filter(active=True)
        if self.instance and self.instance.pk:
            qs = qs | Currency.objects.filter(pk__in=[
                self.instance.currency_x_id, self.instance.currency_y_id, self.instance.currency_z_id,
            ])
        qs = qs.distinct()
        for name in ("currency_x", "currency_y", "currency_z"):
            self.fields[name].queryset = qs
        for name in (
            "rate",
            "margin_manager", "margin_client",
            "margin_manager_yz", "margin_client_yz",
            "margin_manager_xz", "margin_client_xz",
        ):
            self.fields[name].required = False

        css_classes = {
            "rate": "rate", "margin_manager": "mm", "margin_client": "mc",
            "rate_yz": "rate2", "margin_manager_yz": "mm2", "margin_client_yz": "mc2",
            "rate_xz": "rate3", "margin_manager_xz": "mm3", "margin_client_xz": "mc3",
        }
        for field_name, css_class in css_classes.items():
            self.fields[field_name].widget.attrs["class"] = css_class

    def clean(self):
        cleaned = super().clean()
        x, y, z = cleaned.get("currency_x"), cleaned.get("currency_y"), cleaned.get("currency_z")

        if x and y and x.pk == y.pk:
            raise forms.ValidationError("La moneda X y la moneda Y deben ser distintas.")

        rates = {
            "rate": cleaned.get("rate"),
            "rate_yz": cleaned.get("rate_yz"),
            "rate_xz": cleaned.get("rate_xz"),
        }
        entered = {name: value is not None for name, value in rates.items()}
        for name, value in rates.items():
            if value is not None and value <= 0:
                self.add_error(name, "La tasa debe ser mayor que 0.")

        if z:
            if (x and z.pk == x.pk) or (y and z.pk == y.pk):
                self.add_error("currency_z", "La moneda Z debe ser distinta de X y de Y.")
            if sum(entered.values()) < 2:
                raise forms.ValidationError(
                    "Con tres monedas escribe al menos dos de las tres tasas (X→Y, Y→Z, X→Z). "
                    "La tercera se calcula sola."
                )
        else:
            if not entered["rate"]:
                self.add_error("rate", "Escribe la tasa X→Y.")
            cleaned["rate_yz"] = None
            cleaned["rate_xz"] = None
            for name in ("margin_manager_yz", "margin_client_yz", "margin_manager_xz", "margin_client_xz"):
                cleaned[name] = 0

        for field in (
            "margin_manager", "margin_client",
            "margin_manager_yz", "margin_client_yz",
            "margin_manager_xz", "margin_client_xz",
        ):
            value = cleaned.get(field)
            if value is None:
                cleaned[field] = 0
            elif value <= -100:
                self.add_error(field, "El margen debe ser mayor que -100%.")
        return cleaned
    
    
class BeneficiaryComboMixin(forms.Form):
    """
    Un solo campo de beneficiario: se elige de la lista del cliente o se escribe uno nuevo.
    Los datos que la operación necesita y el beneficiario no tiene se piden aparte y, al guardar,
    se le asignan a ese beneficiario. Solo valen los beneficiarios del cliente elegido.
    """
    beneficiary_name = forms.CharField(
        label="Beneficiario",
        widget=forms.TextInput(attrs={
            "autocomplete": "off",
            "placeholder": "Elige de la lista o escribe un nombre nuevo",
        }),
        error_messages={"required": "Elige un beneficiario de la lista o escribe el nombre de uno nuevo."},
    )
    beneficiary_id = forms.CharField(required=False, widget=forms.HiddenInput())

    operation_type = None        # lo define cada formulario
    selected_beneficiary = None  # el beneficiario existente que se eligió (None si es nuevo)
    new_data = None              # datos escritos para completar al beneficiario

    def _existing_client(self, cleaned):
        client_id = cleaned.get("client_id")
        name = (cleaned.get("client_name") or "").strip()
        if client_id and str(client_id).isdigit() and name:
            client = Person.objects.filter(pk=client_id, role="cliente").first()
            # El ID es la selección real; comparar el nombre normalizado evita que
            # espacios, mayúsculas o tildes hagan tratar al cliente como nuevo.
            from core.beneficiaries import normalize_name
            if client and normalize_name(client.name) == normalize_name(name):
                return client
        return None

    def clean(self):
        cleaned = super().clean()
        self.selected_beneficiary = None
        self.new_data = {}
        name = (cleaned.get("beneficiary_name") or "").strip()
        if not name:
            return cleaned  # el propio campo obligatorio ya avisa

        client = self._existing_client(cleaned)
        existing = find_beneficiary(client, name, cleaned.get("beneficiary_id")) if client else None
        self.selected_beneficiary = existing

        op_type = self.operation_type
        destination_type = cleaned.get("destination_type")
        form_fields = OPERATION_DATA_FIELDS[op_type]
        missing = []
        for data_field in required_fields(op_type, destination_type):
            if existing is not None and has_value(existing, data_field):
                continue
            value = cleaned.get(form_fields[data_field])
            if value is None or (isinstance(value, str) and not value.strip()):
                missing.append(FIELD_LABELS[data_field])
            else:
                self.new_data[data_field] = value.strip() if isinstance(value, str) else value
        if missing:
            who = "El beneficiario seleccionado" if existing is not None else "El beneficiario nuevo"
            listed = missing[0] if len(missing) == 1 else ", ".join(missing[:-1]) + " ni " + missing[-1]
            how = "escríbelo en el campo que aparece" if len(missing) == 1 else "escríbelos en los campos que aparecen"
            self.add_error("beneficiary_name", f"{who} no tiene {listed}: {how}.")

        if op_type == "remesa_efectivo":
            province = (existing.province if existing is not None and existing.province_id else None) or cleaned.get("beneficiary_province")
            municipality = (existing.municipality if existing is not None and existing.municipality_id else None) or cleaned.get("beneficiary_municipality")
            if province and municipality and municipality.province_id != province.pk:
                self.add_error("beneficiary_municipality", "Ese municipio no pertenece a la provincia del beneficiario.")

        if op_type == "remesa_transferencia" and destination_type == "wallet" and self.new_data and not cleaned.get("wallet_confirmed"):
            self.add_error("wallet_confirmed", "Confirma que la dirección de wallet y la red son correctas antes de guardar.")
        return cleaned


class RemittanceDetailForm(ClientAutoCreateMixin, BeneficiaryComboMixin, forms.ModelForm):
    operation_type = "remesa_transferencia"
    wallet_confirmed = forms.BooleanField(
        required=False,
        label="He verificado que la dirección de wallet y la red son correctas.",
    )

    class Meta:
        model = Remittance
        fields = ["beneficiary_name", "destination_type", "card_number", "wallet_network", "wallet_address", "observations"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("card_number", "wallet_network", "wallet_address"):
            self.fields[name].required = False


class CashRemittanceDetailForm(ClientAutoCreateMixin, BeneficiaryComboMixin, forms.ModelForm):
    operation_type = "remesa_efectivo"
    beneficiary_municipality = forms.ModelChoiceField(
        queryset=Municipality.objects.all(),
        required=False,
        label="Municipio",
    )
    messaging_currency = forms.ModelChoiceField(
        queryset=Currency.objects.filter(active=True),
        required=False,
        label="Moneda de la mensajería",
    )

    class Meta:
        model = CashRemittance
        fields = [
            "beneficiary_province", "beneficiary_municipality", "beneficiary_address",
            "has_messaging", "messaging_fund", "messaging_currency", "messaging_amount",
            "delivery_fund", "delivery_cost", "delivery_cost_note",
            "observations",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("beneficiary_province", "beneficiary_address"):
            self.fields[name].required = False
        self.fields["beneficiary_municipality"].label_from_instance = lambda m: m.name


class TopupDetailForm(ClientAutoCreateMixin, BeneficiaryComboMixin, FundCapacityFilterMixin, forms.ModelForm):
    operation_type = "recarga"
    phone_number = forms.CharField(
        label="Teléfono del beneficiario",
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    amount = forms.DecimalField(
        label="Monto de recarga",
        widget=forms.NumberInput(attrs={"list": "recharge-amounts-list", "step": "0.01"}),
    )
    promotion = forms.ModelChoiceField(
        queryset=Promotion.objects.filter(status="activa", applicable_operation_types__contains=",recarga,"),
        required=False,
        label="Promoción",
    )
    bonus = forms.ModelChoiceField(
        queryset=Promotion.objects.filter(status="activa", applicable_operation_types__contains=",recarga,"),
        required=False,
        label="Bono",
    )

    class Meta:
        model = Topup
        fields = [
            "phone_number", "promotion", "bonus",
            "operator", "operator_payment_currency", "operator_payment_amount",
            "observations",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["operator"].queryset = _eligible_workers(["operador"])
        self.fields["operator"].required = False
        self.fields["operator_payment_currency"].queryset = Currency.objects.filter(active=True)
        self.fields["operator_payment_currency"].required = False

    def clean(self):
        cleaned = super().clean()
        operator, amount, currency = cleaned.get("operator"), cleaned.get("operator_payment_amount"), cleaned.get("operator_payment_currency")
        if amount is not None and amount <= 0:
            self.add_error("operator_payment_amount", "El pago al operador debe ser mayor que 0.")
        elif amount and not operator:
            self.add_error("operator", "Selecciona el operador al que corresponde el pago.")
        elif amount and not currency:
            self.add_error("operator_payment_currency", "Selecciona la moneda del pago al operador.")
        elif operator and not amount:
            self.add_error("operator_payment_amount", "Escribe el monto del pago al operador.")
        return cleaned


class InternationalTopupDetailForm(ClientAutoCreateMixin, BeneficiaryComboMixin, forms.ModelForm):
    operation_type = "recarga_internacional"
    phone_number = forms.CharField(
        label="Teléfono del beneficiario",
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    promotion = forms.ModelChoiceField(
        queryset=Promotion.objects.filter(status="activa", applicable_operation_types__contains=",recarga_internacional,"),
        label="Promoción",
    )

    class Meta:
        model = InternationalTopup
        fields = ["phone_number", "promotion", "observations"]


class BeneficiaryPhoneForm(forms.ModelForm):
    client = forms.ModelChoiceField(queryset=Person.objects.filter(role="cliente"), label="Cliente")

    class Meta:
        model = BeneficiaryPhone
        fields = ["client", "phone_number", "name", "last_name", "province", "municipality", "address", "card_number", "wallet_network", "wallet_address"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.is_bound:
            province_id = self.data.get("province")
        elif self.instance and self.instance.pk:
            province_id = self.instance.province_id
        else:
            province_id = None

        if province_id and str(province_id).isdigit():
            self.fields["municipality"].queryset = Municipality.objects.filter(province_id=province_id)
        else:
            self.fields["municipality"].queryset = Municipality.objects.none()
        self.fields["municipality"].label_from_instance = lambda m: m.name

    def clean(self):
        cleaned = super().clean()
        client = cleaned.get("client")
        if client and duplicate_name_exists(
            client, cleaned.get("name") or "", cleaned.get("last_name") or "", exclude_pk=self.instance.pk
        ):
            self.add_error("name", "Ya hay otro beneficiario para este cliente con el mismo nombre.")
        return cleaned