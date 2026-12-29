import json
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.db.models import Count, Q, Sum, F, ExpressionWrapper, DecimalField
from django.db.models.functions import Coalesce, TruncMonth
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from core.profit import (
    compute_profit, profit_error_for_form, update_operation_profit,
    _fund_rate_to_usdt,
)

import datetime

from core.models import (
    Fund, Operation, Currency, RechargeAmount, Promotion,
    Person, BeneficiaryPhone, TransferRate, Municipality,
    RateQuote,
)

from core.services import PurchaseRateDecisionNeeded, format_number, get_fund_balance, plan_purchase_rate
from core.services import (
    get_fund_balance, set_operation_status,
    get_remaining_capacity, convert_amount,
)
from core.forms import (
    RemesaOperationForm, RemittanceDetailForm,
    RemesaEfectivoOperationForm, CashRemittanceDetailForm,
    RecargaOperationForm, TopupDetailForm,
    RecargaInternacionalOperationForm, InternationalTopupDetailForm,
    PagoOperationForm, PaymentDetailForm,
    IngresoOperationForm, EmptyDetailForm,
    MovimientoInternoOperationForm, RateQuoteForm, CompraOperationForm,
)

from core.beneficiaries import (
    beneficiary_label, beneficiary_to_dict, find_beneficiary, normalize_name, save_beneficiary,
)

FORM_MAP = {
    "remesa_efectivo": (RemesaEfectivoOperationForm, CashRemittanceDetailForm),
    "remesa_transferencia": (RemesaOperationForm, RemittanceDetailForm),
    "recarga": (RecargaOperationForm, TopupDetailForm),
    "recarga_internacional": (RecargaInternacionalOperationForm, InternationalTopupDetailForm),
    "pago": (PagoOperationForm, PaymentDetailForm),
    "ingreso": (IngresoOperationForm, EmptyDetailForm),
    "compra": (CompraOperationForm, EmptyDetailForm),
    "movimiento_interno": (MovimientoInternoOperationForm, EmptyDetailForm),
}

NO_DETAIL_TYPES = ("ingreso", "movimiento_interno", "compra")
CLIENT_AUTOCOMPLETE_TYPES = ("remesa_efectivo", "remesa_transferencia", "recarga", "recarga_internacional")
PAYMENT_CONVERSION_TYPES = ("remesa_efectivo", "remesa_transferencia", "recarga", "recarga_internacional")
DETAIL_RELATED_NAMES = ("topup", "international_topup", "remittance", "cash_remittance", "payment")


# ---------- Contexto para los formularios ----------

def _client_autocomplete_context():
    clients = Person.objects.filter(role="cliente")
    return {
        "existing_clients": clients,
        "clients_data": {c.name: {"id": c.id, "whatsapp": c.whatsapp, "phone": c.phone} for c in clients},
    }


def _fund_capacity_context():
    period = timezone.now().strftime("%Y-%m")
    data = {}
    for fund in Fund.objects.filter(active=True):
        cap = get_remaining_capacity(fund, period)
        data[fund.id] = {
            "remaining_in": str(cap["remaining_in"]) if cap["remaining_in"] is not None else None,
            "remaining_out": str(cap["remaining_out"]) if cap["remaining_out"] is not None else None,
        }
    return json.dumps(data)


def _conversion_context():
    funds = {}
    currencies = list(Currency.objects.filter(active=True))
    for fund in Fund.objects.filter(active=True).select_related("currency"):
        resolved_rates = {}
        for currency in currencies:
            converted, _reference, factor = convert_amount(
                Decimal("1"), currency, fund.currency, fund=fund
            )
            if factor is not None:
                resolved_rates[str(currency.pk)] = str(factor)
        usdt_units = _fund_rate_to_usdt(fund)
        funds[fund.id] = {
            "currency_id": fund.currency_id,
            "currency_code": fund.currency.code,
            "usdt_units": str(usdt_units) if usdt_units is not None else None,
            "rates": resolved_rates,
        }
    rates = [
        {"base": r.base_currency_id, "quoted": r.quoted_currency_id, "rate": str(r.rate_value)}
        for r in TransferRate.objects.filter(active=True, fund__isnull=True, fund_type__isnull=True)
    ]
    # Para el aviso de la Compra: saldo de cada fondo y sus tasas (contra cada moneda base)
    fund_rates = {
        f.id: {
            "balance": str(get_fund_balance(f)),
            "rates": {str(r.base_currency_id): str(r.rate_value) for r in f.rates.filter(active=True)},
        }
        for f in Fund.objects.filter(active=True)
    }
    return json.dumps({"funds": funds, "rates": rates, "fund_rates": fund_rates})

def _fund_types_context():
    return {f.id: f.type for f in Fund.objects.filter(active=True)}


def _form_context(op_type, op_form, detail_form, **extra):
    context = {"op_form": op_form, "detail_form": detail_form, "selected_type": op_type}

    if op_type in CLIENT_AUTOCOMPLETE_TYPES:
        context.update(_client_autocomplete_context())

    if op_type == "recarga":
        context["recharge_amounts"] = RechargeAmount.objects.filter(
            active=True, side="beneficiario", applicable_operation_types__contains=",recarga,"
        )
        qs = Promotion.objects.filter(status="activa", applicable_operation_types__contains=",recarga,")
        context["promotion_amounts"] = {p.id: str(p.bonus_amount or 0) for p in qs}
        context["bonus_amounts"] = {p.id: str(p.bonus_amount or 0) for p in qs}

    if op_type == "pago":
        context["fund_types_data"] = _fund_types_context()
        eligible_workers = Person.objects.filter(
            role="trabajador", worker_type__in=("gestor", "operador")
        )
        worker_accumulations = {
            str(worker.pk): str(worker.accumulated_usdt or Decimal("0"))
            for worker in eligible_workers
        }

        # Al editar un pago ya completado, se devuelve temporalmente su importe
        # al acumulado de referencia para que la vista previa muestre el saldo
        # anterior a ese pago y luego reste el nuevo importe introducido.
        current_operation = extra.get("operation")
        if current_operation and current_operation.status == "completada":
            current_payment = getattr(current_operation, "payment", None)
            if (
                current_payment
                and current_payment.concept == "trabajador"
                and current_payment.worker_id in eligible_workers.values_list("pk", flat=True)
                and current_payment.amount_usdt is not None
            ):
                worker_key = str(current_payment.worker_id)
                worker_accumulations[worker_key] = str(
                    Decimal(worker_accumulations.get(worker_key, "0"))
                    + current_payment.amount_usdt
                )

        context["worker_accumulations"] = json.dumps(worker_accumulations)

    context["fund_capacity_data"] = _fund_capacity_context()
    context["conversion_data"] = _conversion_context()
    context.update(extra)
    return context


# ---------- Dashboard y listado ----------

def dashboard_view(request):
    period = timezone.now().strftime("%Y-%m")
    funds = Fund.objects.filter(active=True)
    fund_data = [
        {"fund": fund, "balance": get_fund_balance(fund), "capacity": get_remaining_capacity(fund, period)}
        for fund in funds
    ]
    return render(request, "core/dashboard.html", {"fund_data": fund_data})


def operations_list_view(request, fund_id=None):
    operations = Operation.objects.select_related(
    "fund_origin",
    "fund_destination",
    "currency_in",
    "currency_out",
    "profit_currency",
    "topup__operator",
    "topup__operator_payment_currency",
    "gestor",
    "gestor_payment_currency",
).annotate(
    amount_entering=Coalesce("amount_out_converted", "amount_out")
)

    fund = None
    if fund_id:
        fund = get_object_or_404(Fund, pk=fund_id)
        operations = operations.filter(Q(fund_origin_id=fund_id) | Q(fund_destination_id=fund_id))

    date_from = request.GET.get("date_from")
    date_to = request.GET.get("date_to")
    op_type = request.GET.get("type")
    status = request.GET.get("status")
    fund_origin = request.GET.get("fund_origin")
    fund_destination = request.GET.get("fund_destination")
    amount_out_min = request.GET.get("amount_out_min")
    amount_out_max = request.GET.get("amount_out_max")
    amount_in_min = request.GET.get("amount_in_min")
    amount_in_max = request.GET.get("amount_in_max")
    profit_min = request.GET.get("profit_min")
    profit_max = request.GET.get("profit_max")

    if date_from:
        operations = operations.filter(date__gte=date_from)
    if date_to:
        operations = operations.filter(date__lte=date_to)
    if op_type:
        operations = operations.filter(type=op_type)
    if status:
        operations = operations.filter(status=status)
    if fund_origin:
        operations = operations.filter(fund_origin_id=fund_origin)
    if fund_destination:
        operations = operations.filter(fund_destination_id=fund_destination)
    # "Entra" filtra por el monto que realmente entra al fondo (ya convertido)
    if amount_out_min:
        operations = operations.filter(amount_entering__gte=amount_out_min)
    if amount_out_max:
        operations = operations.filter(amount_entering__lte=amount_out_max)
    if amount_in_min:
        operations = operations.filter(amount_in__gte=amount_in_min)
    if amount_in_max:
        operations = operations.filter(amount_in__lte=amount_in_max)
    if profit_min:
        operations = operations.filter(profit_amount__gte=profit_min)
    if profit_max:
        operations = operations.filter(profit_amount__lte=profit_max)

    sort_columns = [
        ("date", "Fecha"),
        ("type", "Tipo"),
        ("status", "Estado"),
        ("fund_origin__name", "Origen"),
        ("fund_destination__name", "Destino"),
        ("amount_in", "Sale"),
        ("amount_entering", "Entra"),
        ("profit_amount", "Ganancia"),
    ]
    valid_sorts = set()
    for field, _ in sort_columns:
        valid_sorts.add(field)
        valid_sorts.add(f"-{field}")

    sort = request.GET.get("sort", "-date")
    if sort not in valid_sorts:
        sort = "-date"

    operations = operations.order_by(sort, "-id")

    base_params = request.GET.copy()
    sort_links = []
    for field, label in sort_columns:
        if sort == field:
            next_sort, arrow = f"-{field}", " ▲"
        elif sort == f"-{field}":
            next_sort, arrow = field, " ▼"
        else:
            next_sort, arrow = field, ""
        params = base_params.copy()
        params["sort"] = next_sort
        sort_links.append({"label": label, "arrow": arrow, "query": params.urlencode()})

    context = {
        "operations": operations,
        "status_choices": Operation.STATUS_CHOICES,
        "type_choices": Operation.TYPE_CHOICES,
        "funds": Fund.objects.filter(active=True),
        "current_sort": sort,
        "sort_links": sort_links,
        "filters": request.GET,
        "fund": fund,
    }
    return render(request, "core/operations_list.html", context)

# ---------- Lógica de operaciones ----------

def _get_detail_instance(operation):
    for attr in DETAIL_RELATED_NAMES:
        instance = getattr(operation, attr, None)
        if instance:
            return instance
    return None


def _apply_operation_type_logic(op_type, operation, detail_form):
    """
    Aplica moneda/monto automáticos y la conversión de moneda según el tipo
    de operación. Se usa tanto al crear como al editar, para que ambos
    caminos calculen exactamente igual.
    Devuelve (mensaje_de_error_o_None, messaging_converted_o_None).
    """
    if op_type == "recarga":
        if operation.fund_origin:
            operation.currency_in = operation.fund_origin.currency
        operation.amount_in = detail_form.cleaned_data.get("amount")

    if op_type in ("recarga_internacional", "remesa_efectivo", "remesa_transferencia"):
        if operation.fund_origin:
            operation.currency_in = operation.fund_origin.currency

    if op_type == "ingreso":
        if operation.fund_destination:
            operation.currency_out = operation.fund_destination.currency

    if op_type in ("movimiento_interno", "compra"):
        if operation.fund_origin:
            operation.currency_in = operation.fund_origin.currency
        if operation.fund_destination:
            operation.currency_out = operation.fund_destination.currency

    if op_type in PAYMENT_CONVERSION_TYPES and operation.fund_destination and operation.currency_out and operation.amount_out is not None:
        converted, rate, rate_value = convert_amount(operation.amount_out, operation.currency_out, operation.fund_destination.currency, fund=operation.fund_destination, source_fund=operation.fund_origin, target_fund=operation.fund_destination)
        if converted is None:
            return (
                f"No existe una tasa configurada entre {operation.currency_out.code} y "
                f"{operation.fund_destination.currency.code} para el pago del cliente. "
                f"Créala primero en Configuración > Tasas de cambio."
            ), None
        operation.amount_out_converted = converted

    # Remuneración del gestor: se convierte con tasas generales y se guarda como dato histórico.
    manager_amount = operation.gestor_payment_amount
    manager_currency = operation.gestor_payment_currency
    if manager_amount is not None:
        if manager_amount <= 0:
            return "El pago al gestor debe ser mayor que cero.", None
        if operation.gestor is None or operation.gestor.worker_type != "gestor":
            return "Selecciona un gestor para registrar su remuneración.", None
        if manager_currency is None:
            return "Selecciona la moneda del pago al gestor.", None
        manager_usdt, _, _ = convert_amount(manager_amount, manager_currency, Currency.objects.filter(code="USDT").first(), fund=operation.fund_origin)
        if manager_usdt is None:
            return f"No existe una tasa aplicable entre {manager_currency.code} y USDT para el pago al gestor.", None
        operation.gestor_payment_usdt = manager_usdt
    else:
        operation.gestor_payment_usdt = None
        if operation.gestor_payment_currency is not None:
            operation.gestor_payment_currency = None

    # Recarga nacional: remuneración del operador, sin salida inmediata de un fondo.
    if op_type == "recarga":
        operator = detail_form.cleaned_data.get("operator")
        operator_amount = detail_form.cleaned_data.get("operator_payment_amount")
        operator_currency = detail_form.cleaned_data.get("operator_payment_currency")
        if operator_amount:
            if operator_amount <= 0:
                return "El pago al operador debe ser mayor que cero.", None
            if operator is None or operator.worker_type != "operador":
                return "Selecciona el operador al que corresponde la remuneración.", None
            if operator_currency is None:
                return "Selecciona la moneda del pago al operador.", None
            usdt = Currency.objects.filter(code="USDT").first()
            operator_usdt, _, _ = convert_amount(operator_amount, operator_currency, usdt, fund=operation.fund_origin)
            if operator_usdt is None:
                return f"No existe una tasa aplicable entre {operator_currency.code} y USDT para el pago al operador.", None
            detail_form.cleaned_data["operator_payment_usdt"] = operator_usdt
        elif operator or operator_currency:
            return "Para registrar el operador debes indicar también el importe y la moneda.", None

    # Pago a gestor/operador: ambos importes se relacionan con la tasa del fondo elegido.
    if op_type == "pago" and detail_form.cleaned_data.get("concept") == "trabajador":
        worker = detail_form.cleaned_data.get("worker")
        if worker is None or worker.role != "trabajador" or worker.worker_type not in ("gestor", "operador"):
            return "Selecciona un gestor u operador de la lista.", None
        if operation.fund_origin is None:
            return "Selecciona el fondo del que sale el pago.", None
        amount_usdt = detail_form.cleaned_data.get("amount_usdt")
        amount_fund = operation.amount_in
        rate_units_per_usdt = _fund_rate_to_usdt(operation.fund_origin)
        if rate_units_per_usdt is None or rate_units_per_usdt <= 0:
            return f"No existe una tasa aplicable para convertir {operation.fund_origin.currency.code} a USDT desde ese fondo.", None
        if amount_usdt is not None:
            if amount_usdt <= 0:
                return "El equivalente en USDT debe ser mayor que cero.", None
            amount_fund = amount_usdt * rate_units_per_usdt
            operation.amount_in = amount_fund
        elif amount_fund is not None:
            if amount_fund <= 0:
                return "El importe del pago debe ser mayor que cero.", None
            amount_usdt = amount_fund / rate_units_per_usdt
            detail_form.cleaned_data["amount_usdt"] = amount_usdt
        else:
            return "Escribe el importe en la moneda del fondo o su equivalente en USDT.", None
        detail_form.instance.amount_usdt = amount_usdt

    messaging_converted = None
    if op_type == "remesa_efectivo" and detail_form.cleaned_data.get("has_messaging"):
        m_fund = detail_form.cleaned_data.get("messaging_fund")
        m_currency = detail_form.cleaned_data.get("messaging_currency")
        m_amount = detail_form.cleaned_data.get("messaging_amount")
        if m_fund and m_currency and m_amount is not None:
            messaging_converted, m_rate, m_rate_value = convert_amount(m_amount, m_currency, m_fund.currency, fund=m_fund)
            if messaging_converted is None:
                return (
                    f"No existe una tasa configurada entre {m_currency.code} y {m_fund.currency.code} "
                    f"para la mensajería. Créala primero en Configuración > Tasas de cambio."
                ), None

    profit_error = profit_error_for_form(op_type, operation, detail_form.cleaned_data, messaging_converted)
    if profit_error:
        return profit_error, None

    return None, messaging_converted


def _apply_detail_extras(op_type, operation, detail, detail_form, messaging_converted):
    if op_type == "recarga":
        detail.predefined_amount = RechargeAmount.objects.filter(
            amount=operation.amount_in, active=True, side="beneficiario"
        ).first()
        detail.operator_payment_usdt = detail_form.cleaned_data.get("operator_payment_usdt")

    if op_type == "recarga_internacional":
        promo = detail.promotion
        if promo:
            detail.promotion_name = promo.name

    if op_type == "remesa_efectivo" and detail.has_messaging:
        detail.messaging_amount_converted = messaging_converted



BENEFICIARY_TYPES = ("recarga", "recarga_internacional", "remesa_efectivo", "remesa_transferencia")


def client_beneficiaries_view(request):
    """Beneficiarios de un cliente, para la lista desplegable de las operaciones (JSON)."""
    client_id = request.GET.get("client_id", "")
    items = []
    if client_id.isdigit():
        qs = BeneficiaryPhone.objects.filter(client_id=client_id, client__role="cliente")
        items = sorted((beneficiary_to_dict(b) for b in qs), key=lambda d: normalize_name(d["label"]))
    return JsonResponse({"beneficiaries": items})


def _apply_beneficiary(op_type, detail, detail_form):
    """
    Deja el beneficiario guardado en la lista del cliente (lo crea si es nuevo; si ya existía, le
    asigna solo los datos que le faltaban) y copia sus datos a la operación.
    """
    if op_type not in BENEFICIARY_TYPES:
        return
    client = detail.sender if op_type == "remesa_transferencia" else detail.client
    typed_name = detail_form.cleaned_data["beneficiary_name"].strip()
    beneficiary = save_beneficiary(client, typed_name, detail_form.selected_beneficiary, detail_form.new_data)

    if op_type in ("recarga", "recarga_internacional"):
        detail.phone_number = beneficiary.phone_number
    elif op_type == "remesa_efectivo":
        detail.beneficiary_first_name = beneficiary.name
        detail.beneficiary_last_name = beneficiary.last_name
        detail.beneficiary_phone = beneficiary.phone_number
        detail.beneficiary_province = beneficiary.province
        detail.beneficiary_municipality = beneficiary.municipality
        detail.beneficiary_address = beneficiary.address
    elif op_type == "remesa_transferencia":
        detail.beneficiary_name = beneficiary_label(beneficiary)
        detail.beneficiary_phone = beneficiary.phone_number
        if detail.destination_type == "wallet":
            detail.card_number = ""
            detail.wallet_network = beneficiary.wallet_network
            detail.wallet_address = beneficiary.wallet_address
        else:
            detail.card_number = beneficiary.card_number
            detail.wallet_network = ""
            detail.wallet_address = ""


def _beneficiary_initial(op_type, detail, client):
    """Qué mostrar en el campo de beneficiario al editar una operación ya guardada."""
    if op_type == "remesa_efectivo":
        name = f"{detail.beneficiary_first_name} {detail.beneficiary_last_name}".strip()
    elif op_type == "remesa_transferencia":
        name = detail.beneficiary_name
    else:
        match = BeneficiaryPhone.objects.filter(client=client, phone_number=detail.phone_number).first()
        name = beneficiary_label(match) if match else ""
    found = find_beneficiary(client, name) if name else None
    return {
        "beneficiary_name": beneficiary_label(found) if found else name,
        "beneficiary_id": found.pk if found else "",
    }


# ---------- Vistas parciales (HTMX / JSON) ----------

def operation_fields_partial_view(request):
    op_type = request.GET.get("type", "remesa_efectivo")
    op_form_class, detail_form_class = FORM_MAP.get(op_type, FORM_MAP["remesa_efectivo"])
    context = _form_context(op_type, op_form_class(), detail_form_class())
    return render(request, "core/_operation_fields.html", context)


def beneficiary_phones_partial_view(request):
    # En desuso: ya lo reemplaza beneficiary_search_view
    client_id = request.GET.get("client") or request.GET.get("sender") or request.GET.get("client_id")
    phones = []
    if client_id:
        phones = BeneficiaryPhone.objects.filter(client_id=client_id).values_list("phone_number", flat=True)
    return render(request, "core/_beneficiary_phones_datalist.html", {"phones": phones})


def beneficiary_search_view(request):
    """Busca entre los beneficiarios de un cliente. Devuelve JSON para la caja de búsqueda."""
    client_id = request.GET.get("client_id", "")
    q = (request.GET.get("q") or "").strip()
    mode = request.GET.get("mode", "telefono")
    limit = 50 if request.GET.get("all") else 8
    results = []

    if client_id.isdigit():
        qs = BeneficiaryPhone.objects.filter(client_id=client_id).select_related("province", "municipality")
        if mode == "efectivo":
            qs = qs.exclude(phone_number="", address="")
            if q:
                qs = qs.filter(Q(phone_number__icontains=q) | Q(address__icontains=q))
        elif mode == "tarjeta":
            qs = qs.exclude(card_number="")
            if q:
                qs = qs.filter(card_number__icontains=q)
        elif mode == "wallet":
            qs = qs.exclude(wallet_address="")
            if q:
                qs = qs.filter(wallet_address__icontains=q)
        else:
            qs = qs.exclude(phone_number="")
            if q:
                qs = qs.filter(phone_number__icontains=q)

        for b in qs.order_by("-id")[:limit]:
            results.append({
                "id": b.id,
                "name": b.name,
                "last_name": b.last_name,
                "phone_number": b.phone_number,
                "address": b.address,
                "province": b.province.name if b.province else "",
                "municipality": b.municipality.name if b.municipality else "",
                "card_number": b.card_number,
                "wallet_network": b.wallet_network,
                "wallet_address": b.wallet_address,
            })

    return JsonResponse({"results": results})


def municipalities_partial_view(request):
    province_id = request.GET.get("beneficiary_province")
    municipalities = Municipality.objects.filter(province_id=province_id) if province_id else Municipality.objects.none()
    return render(request, "core/_municipalities_options.html", {"municipalities": municipalities})


# ---------- Crear, ver, editar operaciones ----------

def _render_operation_create_error(request, op_form, detail_form, op_type):
    return render(request, "core/operation_create.html", _form_context(op_type, op_form, detail_form))


@transaction.atomic
def operation_create_view(request):
    if request.method == "POST":
        op_type = request.POST.get("type", "remesa_efectivo")
        op_form_class, detail_form_class = FORM_MAP.get(
            op_type, FORM_MAP["remesa_efectivo"]
        )
        op_form = op_form_class(request.POST)
        detail_form = detail_form_class(request.POST)

        if op_form.is_valid() and detail_form.is_valid():
            operation = op_form.save(commit=False)
            operation.type = op_type
            requested_status = operation.status or "pendiente"
            operation.status = "pendiente"

            if op_type == "compra":
                operation.purchase_calc = {
                    "scope": {
                        "rate_base_scope": op_form.cleaned_data.get(
                            "rate_base_scope", "fondo"
                        ),
                        "rate_quoted_scope": op_form.cleaned_data.get(
                            "rate_quoted_scope", "fondo"
                        ),
                    }
                }

            error, messaging_converted = _apply_operation_type_logic(
                op_type, operation, detail_form
            )

            if error:
                op_form.add_error(None, error)
                return _render_operation_create_error(
                    request, op_form, detail_form, op_type
                )

            operation.save()

            if op_type in NO_DETAIL_TYPES:
                try:
                    set_operation_status(operation, requested_status)
                except PurchaseRateDecisionNeeded:
                    return redirect(
                        "core:purchase_rate_decision",
                        pk=operation.pk,
                    )

                return redirect("core:operations_list")

            detail = detail_form.save(commit=False)
            detail.operation = operation

            if op_type in CLIENT_AUTOCOMPLETE_TYPES:
                client = detail_form.resolve_client()

                if op_type in (
                    "recarga",
                    "recarga_internacional",
                    "remesa_efectivo",
                ):
                    detail.client = client
                elif op_type == "remesa_transferencia":
                    detail.sender = client

            _apply_detail_extras(
                op_type,
                operation,
                detail,
                detail_form,
                messaging_converted,
            )
            _apply_beneficiary(op_type, detail, detail_form)
            detail.save()

            try:
                set_operation_status(operation, requested_status)
            except PurchaseRateDecisionNeeded:
                return redirect(
                    "core:purchase_rate_decision",
                    pk=operation.pk,
                )

            return redirect("core:operations_list")

        return _render_operation_create_error(
            request, op_form, detail_form, op_type
        )

    op_type = request.GET.get("type", "remesa_efectivo")
    op_form_class, detail_form_class = FORM_MAP.get(
        op_type, FORM_MAP["remesa_efectivo"]
    )
    op_form = op_form_class()
    detail_form = detail_form_class()

    return _render_operation_create_error(
        request, op_form, detail_form, op_type
    )

def operation_update_status_view(request, pk):
    operation = get_object_or_404(Operation, pk=pk)

    if request.method == "POST":
        new_status = request.POST.get("status")

        if new_status in dict(Operation.STATUS_CHOICES):
            try:
                set_operation_status(operation, new_status)
            except PurchaseRateDecisionNeeded:
                if operation.type == "compra" and new_status == "completada":
                    return redirect(
                        "core:purchase_rate_decision",
                        pk=operation.pk,
                    )
                raise

    return redirect("core:operations_list")


def _model_instance_fields(instance):
    if instance is None:
        return []
    result = []
    for f in instance._meta.get_fields():
        if not hasattr(f, "verbose_name"):
            continue
        if f.name in ("id", "operation"):
            continue
        try:
            if getattr(f, "choices", None):
                value = getattr(instance, f"get_{f.name}_display")()
            else:
                value = getattr(instance, f.name)
        except AttributeError:
            continue
        result.append({"label": f.verbose_name, "value": value})
    return result


def operation_detail_view(request, pk):
    operation = get_object_or_404(Operation, pk=pk)
    detail = _get_detail_instance(operation)
    movements = operation.fund_movements.select_related("fund").all()
    context = {
        "operation": operation,
        "detail": detail,
        "detail_fields": _model_instance_fields(detail),
        "movements": movements,
    }
    return render(request, "core/operation_detail.html", context)



@transaction.atomic
def operation_edit_view(request, pk):
    operation = get_object_or_404(
        Operation.objects.select_for_update(),
        pk=pk,
    )
    op_type = operation.type
    op_form_class, detail_form_class = FORM_MAP.get(
        op_type, FORM_MAP["remesa_efectivo"]
    )
    detail_instance = _get_detail_instance(operation)

    client_person = None
    if detail_instance and op_type in (
        "recarga", "recarga_internacional", "remesa_efectivo"
    ):
        client_person = detail_instance.client
    elif detail_instance and op_type == "remesa_transferencia":
        client_person = detail_instance.sender

    initial = {}
    if client_person:
        initial = {
            "client_name": client_person.name,
            "client_whatsapp": client_person.whatsapp,
            "client_phone": client_person.phone,
            "client_id": client_person.id,
        }
    if detail_instance and client_person and op_type in BENEFICIARY_TYPES:
        initial.update(
            _beneficiary_initial(op_type, detail_instance, client_person)
        )

    if request.method == "POST":
        op_form = op_form_class(request.POST, instance=operation)

        if detail_instance is not None:
            detail_form = detail_form_class(
                request.POST, instance=detail_instance
            )
        else:
            detail_form = detail_form_class(request.POST)

        if op_form.is_valid() and detail_form.is_valid():
            previous_status = operation.status
            requested_status = (
                op_form.cleaned_data.get("status") or previous_status
            )

            operation = op_form.save(commit=False)
            operation.type = op_type
            operation.status = previous_status

            if op_type == "compra":
                previous_calc = (
                    operation.purchase_calc
                    if isinstance(operation.purchase_calc, dict)
                    else {}
                )
                operation.purchase_calc = {
                    **previous_calc,
                    "scope": {
                        "rate_base_scope": op_form.cleaned_data.get(
                            "rate_base_scope", "fondo"
                        ),
                        "rate_quoted_scope": op_form.cleaned_data.get(
                            "rate_quoted_scope", "fondo"
                        ),
                    },
                }

            error, messaging_converted = _apply_operation_type_logic(
                op_type, operation, detail_form
            )

            if error:
                op_form.add_error(None, error)
                return render(
                    request,
                    "core/operation_edit.html",
                    _form_context(
                        op_type,
                        op_form,
                        detail_form,
                        operation=operation,
                    ),
                )

            if previous_status == "completada":
                # Revertir los movimientos anteriores.
                # La transacción exterior garantiza que esta reversión
                # también se deshaga si falla cualquier paso posterior.
                set_operation_status(operation, "pendiente")
                operation.status = "pendiente"

            operation.save()

            if detail_instance is not None:
                detail = detail_form.save(commit=False)
                detail.operation = operation

                if op_type in CLIENT_AUTOCOMPLETE_TYPES:
                    client = detail_form.resolve_client()

                    if op_type in (
                        "recarga",
                        "recarga_internacional",
                        "remesa_efectivo",
                    ):
                        detail.client = client
                    elif op_type == "remesa_transferencia":
                        detail.sender = client

                _apply_detail_extras(
                    op_type,
                    operation,
                    detail,
                    detail_form,
                    messaging_converted,
                )
                _apply_beneficiary(op_type, detail, detail_form)
                detail.save()

            if (
                previous_status == "completada"
                or requested_status != previous_status
            ):
                set_operation_status(operation, requested_status)
            else:
                update_operation_profit(operation)

                from core.services import recalculate_worker_accumulations
                recalculate_worker_accumulations()

            return redirect("core:operations_list")

    else:
        op_form = op_form_class(instance=operation)

        if detail_instance is not None:
            detail_form = detail_form_class(
                instance=detail_instance,
                initial=initial,
            )
        else:
            detail_form = detail_form_class(initial=initial)

    return render(
        request,
        "core/operation_edit.html",
        _form_context(
            op_type,
            op_form,
            detail_form,
            operation=operation,
        ),
    )


# ---------- Reportes ----------

def _fund_flows():
    """
    Entradas y salidas de cada fondo, calculadas desde las operaciones
    COMPLETADAS (igual que las mueve set_operation_status):
        entra = pago del cliente (ya convertido) + cargo de mensajería
        sale  = monto que sale del fondo origen + costo real de entrega
    y la ganancia (en USDT) de las operaciones cuyo pago recibe cada fondo.
    Devuelve (fund_monthly, fund_totals).
    """
    from core.models import CashRemittance, Topup

    completed = Operation.objects.filter(status="completada")
    flows = {}  # (fund_id, "YYYY-MM") -> {"entra": x, "sale": y}

    funds_for_conversion = {
        f.id: f for f in Fund.objects.select_related("currency")
    }

    def add(fund_id, month, key, total):
        if fund_id is None or not total:
            return
        fund = funds_for_conversion.get(fund_id)
        if fund is None:
            return

        # La gráfica compara entra, sale y ganancia en USDT.
        # _fund_rate_to_usdt devuelve unidades de moneda del fondo por 1 USDT.
        if fund.currency.code == "USDT":
            amount_usdt = Decimal(str(total))
        else:
            rate_value = _fund_rate_to_usdt(fund)
            # No mostrar importes en otra moneda como si fueran USDT.
            if rate_value is None or rate_value <= 0:
                return
            amount_usdt = Decimal(str(total)) / rate_value

        month_str = month.strftime("%Y-%m") if month else ""
        entry = flows.setdefault((fund_id, month_str), {"entra": 0.0, "sale": 0.0})
        entry[key] += float(amount_usdt)

    for r in (
        completed.filter(fund_destination__isnull=False)
        .annotate(month=TruncMonth("date"), entering=Coalesce("amount_out_converted", "amount_out"))
        .values("month", "fund_destination_id")
        .annotate(total=Sum("entering"))
    ):
        add(r["fund_destination_id"], r["month"], "entra", r["total"])

    for r in (
        completed.filter(fund_origin__isnull=False)
        .annotate(month=TruncMonth("date"))
        .values("month", "fund_origin_id")
        .annotate(total=Sum("amount_in"))
    ):
        add(r["fund_origin_id"], r["month"], "sale", r["total"])

    cash = CashRemittance.objects.filter(operation__status="completada", has_messaging=True)

    for r in (
        cash.filter(messaging_fund__isnull=False, messaging_amount__isnull=False)
        .annotate(month=TruncMonth("operation__date"), charge=Coalesce("messaging_amount_converted", "messaging_amount"))
        .values("month", "messaging_fund_id")
        .annotate(total=Sum("charge"))
    ):
        add(r["messaging_fund_id"], r["month"], "entra", r["total"])

    for r in (
        cash.filter(delivery_fund__isnull=False, delivery_cost__isnull=False)
        .annotate(month=TruncMonth("operation__date"))
        .values("month", "delivery_fund_id")
        .annotate(total=Sum("delivery_cost"))
    ):
        add(r["delivery_fund_id"], r["month"], "sale", r["total"])
        
    # La ganancia (USDT) de cada operación va al fondo que recibe el pago del cliente
    profit_by_fund = {
        r["fund_destination_id"]: float(r["total"] or 0)
        for r in (
            completed.filter(profit_amount__isnull=False, fund_destination__isnull=False)
            .values("fund_destination_id")
            .annotate(total=Sum(F("profit_amount") + F("worker_payment_deduction_usdt"), output_field=DecimalField(max_digits=20, decimal_places=8)))
        )
    }
    # Los pagos a gestores/operadores reducen la rentabilidad del fondo del que sale el pago.
    for r in (
        completed.filter(type="pago", profit_amount__lt=0, fund_origin__isnull=False)
        .values("fund_origin_id").annotate(total=Sum("profit_amount"))
    ):
        profit_by_fund[r["fund_origin_id"]] = profit_by_fund.get(r["fund_origin_id"], 0.0) + float(r["total"] or 0)

    funds = {f.id: f for f in Fund.objects.select_related("currency")}

    fund_monthly = []
    for (fund_id, month_str), v in flows.items():
        f = funds[fund_id]
        fund_monthly.append({
            "month": month_str,
            "fund": f"{f.name} ({f.currency.code})",
            "entra": round(v["entra"], 4),
            "sale": round(v["sale"], 4),
        })
    fund_monthly.sort(key=lambda e: (e["month"], e["fund"]))

    fund_totals = []
    for f in sorted(funds.values(), key=lambda f: f.name.lower()):
        entra = sum(v["entra"] for (fid, _), v in flows.items() if fid == f.id)
        sale = sum(v["sale"] for (fid, _), v in flows.items() if fid == f.id)
        profit = profit_by_fund.get(f.id, 0.0)
        if not f.active and not entra and not sale and not profit:
            continue
        fund_totals.append({
            "fund": f.name,
            "currency": f.currency.code,
            "entra": round(entra, 4),
            "sale": round(sale, 4),
            "profit": round(profit, 8),
        })
    return fund_monthly, fund_totals


def _profit_data():
    """
    Ganancia (en USDT) de las operaciones COMPLETADAS, tal como quedó guardada en cada una.
    Cada ganancia va al fondo que recibe el pago del cliente.
    Devuelve (ganancia por fondo y mes, ganancia por tipo de operación y mes).
    """
    type_labels = dict(Operation.TYPE_CHOICES)
    funds = {f.id: f for f in Fund.objects.select_related("currency")}
    completed = Operation.objects.filter(status="completada", profit_amount__isnull=False)

    def month_label(d):
        return d.strftime("%Y-%m") if d else ""

    by_fund = []
    for r in (
        completed.filter(fund_destination__isnull=False)
        .annotate(month=TruncMonth("date"))
        .values("month", "fund_destination_id")
        .annotate(total=Sum(F("profit_amount") + F("worker_payment_deduction_usdt"), output_field=DecimalField(max_digits=20, decimal_places=8)))
        .order_by("month")
    ):
        f = funds[r["fund_destination_id"]]
        by_fund.append({
            "month": month_label(r["month"]),
            "fund": f"{f.name} ({f.currency.code})",
            "profit": round(float(r["total"] or 0), 8),
        })

    for r in (
        completed.filter(type="pago", profit_amount__lt=0, fund_origin__isnull=False)
        .annotate(month=TruncMonth("date"))
        .values("month", "fund_origin_id")
        .annotate(total=Sum("profit_amount"))
        .order_by("month")
    ):
        f = funds[r["fund_origin_id"]]
        month = month_label(r["month"])
        fund_label = f"{f.name} ({f.currency.code})"
        existing = next((row for row in by_fund if row["month"] == month and row["fund"] == fund_label), None)
        if existing:
            existing["profit"] = round(existing["profit"] + float(r["total"] or 0), 8)
        else:
            by_fund.append({"month": month, "fund": fund_label, "profit": round(float(r["total"] or 0), 8)})

    by_type = [
        {
            "month": month_label(r["month"]),
            "type": type_labels.get(r["type"], r["type"]),
            "profit": round(float(r["total"] or 0), 8),
        }
        for r in (
            completed.annotate(month=TruncMonth("date"))
            .values("month", "type")
            .annotate(total=Sum(F("profit_amount") + F("worker_payment_deduction_usdt"), output_field=DecimalField(max_digits=20, decimal_places=8)))
            .order_by("month")
        )
    ]
    return by_fund, by_type


def reports_view(request):
    from core.models import CashRemittance

    type_labels = dict(Operation.TYPE_CHOICES)

    def month_label(d):
        return d.strftime("%Y-%m") if d else ""

    completed = Operation.objects.filter(status="completada")

    # 1) Cantidad de operaciones por mes y tipo (no se suman montos de monedas distintas)
    ops_qs = (
        completed.annotate(month=TruncMonth("date"))
        .values("month", "type")
        .annotate(count=Count("id"))
        .order_by("month")
    )
    operations_by_month = [
        {"month": month_label(r["month"]), "type": type_labels.get(r["type"], r["type"]), "count": r["count"]}
        for r in ops_qs
    ]

    # 2) Mensajería por mes, separada por la moneda de su fondo
    messaging_qs = (
        CashRemittance.objects.filter(has_messaging=True, operation__status="completada")
        .annotate(
            month=TruncMonth("operation__date"),
            amount=Coalesce("messaging_amount_converted", "messaging_amount"),
        )
        .values("month", "messaging_fund__currency__code")
        .annotate(count=Count("id"), total=Sum("amount"))
        .order_by("month")
    )
    messaging_by_month = [
        {
            "month": month_label(r["month"]),
            "currency": r["messaging_fund__currency__code"] or "—",
            "count": r["count"],
            "total": float(r["total"] or 0),
        }
        for r in messaging_qs
    ]

    # 3) Provincias con mayor movimiento (remesas en efectivo completadas)
    provinces_qs = (
        CashRemittance.objects.filter(operation__status="completada", beneficiary_province__isnull=False)
        .values("beneficiary_province__name")
        .annotate(count=Count("id"))
        .order_by("-count")[:10]
    )
    provinces_stats = [
        {"province": r["beneficiary_province__name"], "count": r["count"]}
        for r in provinces_qs
    ]

    # 4) Entra, sale y ganancia por fondo (total y por mes)
    fund_monthly, fund_totals = _fund_flows()

    # 5) Ganancia por fondo y por tipo de operación, por mes
    profit_by_fund, profit_by_type = _profit_data()

    context = {
        "operations_by_month_json": json.dumps(operations_by_month),
        "messaging_by_month_json": json.dumps(messaging_by_month),
        "fund_monthly_json": json.dumps(fund_monthly),
        "fund_totals_json": json.dumps(fund_totals),
        "profit_by_fund_json": json.dumps(profit_by_fund),
        "profit_by_type_json": json.dumps(profit_by_type),
        "provinces_stats": provinces_stats,
    }
    return render(request, "core/reports.html", context)

def catalogs_index_view(request):
    return render(request, "core/catalogs_index.html")


# ---------- Calculadora de tasas ----------

def rate_calculator_view(request):
    new_form = RateQuoteForm()
    if request.method == "POST":
        new_form = RateQuoteForm(request.POST)
        if new_form.is_valid():
            new_form.save()
            return redirect("core:rate_calculator")
    context = {
        "new_form": new_form,
        "quotes": RateQuote.objects.select_related("currency_x", "currency_y"),
        "all_currencies": Currency.objects.order_by("code"),
    }
    return render(request, "core/rate_calculator.html", context)


def rate_quote_update_view(request, pk):
    quote = get_object_or_404(RateQuote, pk=pk)
    if request.method == "POST":
        form = RateQuoteForm(request.POST, instance=quote)
        if form.is_valid():
            form.save()
            messages.success(request, "Tasa guardada.")
        else:
            for errors in form.errors.values():
                for error in errors:
                    messages.error(request, error)
    return redirect("core:rate_calculator")


def rate_quote_delete_view(request, pk):
    quote = get_object_or_404(RateQuote, pk=pk)
    if request.method == "POST":
        quote.delete()
    return redirect("core:rate_calculator")


def municipalities_json_view(request):
    """Municipios de una provincia, para los desplegables dependientes (JSON)."""
    province_id = request.GET.get("province_id", "")
    items = []
    if province_id.isdigit():
        items = list(Municipality.objects.filter(province_id=province_id).order_by("name").values("id", "name"))
    return JsonResponse({"municipalities": items})

def profit_preview_view(request):
    """Ganancia estimada de lo que se está llenando en el formulario. No guarda nada."""
    g = request.GET

    def dec(name):
        try:
            value = Decimal((g.get(name) or "").strip())
        except Exception:
            return None
        return value if value.is_finite() else None

    def obj(model, name):
        value = g.get(name) or ""
        return model.objects.filter(pk=value).first() if value.isdigit() else None

    messaging = None
    if g.get("has_messaging") == "true":
        messaging = {
            "has": True,
            "amount": dec("messaging_amount"),
            "currency": obj(Currency, "messaging_currency"),
            "fund": obj(Fund, "messaging_fund"),
            "delivery_fund": obj(Fund, "delivery_fund"),
            "delivery_cost": dec("delivery_cost"),
        }

    result = compute_profit(
        g.get("type", ""),
        fund_origin=obj(Fund, "fund_origin"),
        fund_destination=obj(Fund, "fund_destination"),
        amount_in=dec("amount_in"),
        amount_out=dec("amount_out"),
        currency_out=obj(Currency, "currency_out"),
        messaging=messaging,
    )
    amount = result["amount"]
    return JsonResponse({
        "incomplete": result["incomplete"],
        "amount": "{:,.4f}".format(amount) if amount is not None else None,
        "currency": result["currency"].code if result["currency"] else "",
        "note": result["note"],
    })
    
def purchase_rate_decision_view(request, pk):
    """
    Pantalla para decidir la tasa de una Compra cuando el promedio ponderado no da un valor válido:
    usar la tasa de la propia compra o escribir una a mano.
    """
    operation = get_object_or_404(
        Operation.objects.select_related("fund_origin__currency", "fund_destination__currency"),
        pk=pk, type="compra",
    )
    if operation.status == "completada":
        return redirect("core:operations_list")

    try:
        plan_purchase_rate(operation)
    except PurchaseRateDecisionNeeded as exc:
        calc = exc.calc
    else:
        # Ya no hace falta decidir (algo cambió desde entonces): se completa con el promedio normal
        set_operation_status(operation, "completada")
        return redirect("core:operations_list")

    error = ""
    if request.method == "POST":
        choice = request.POST.get("choice")
        rate_choice = None
        if choice == "tc":
            rate_choice = "tc"
        elif choice == "manual":
            try:
                value = Decimal((request.POST.get("manual_rate") or "").strip())
                if not value.is_finite() or value <= 0:
                    raise ValueError
                rate_choice = ("manual", value)
            except Exception:
                error = "Escribe una tasa mayor que 0."
        else:
            error = "Elige una de las dos opciones."
        if rate_choice is not None:
            set_operation_status(operation, "completada", rate_choice=rate_choice)
            messages.success(request, "Compra completada y tasa seleccionada actualizada.")
            return redirect("core:operations_list")

    rows = [
        ("Saldo del fondo antes de la compra (FA)", format_number(calc["FA"])),
        ("Tasa actual del fondo (TA)", format_number(calc["TA"])),
        ("FA ÷ TA (CA)", format_number(calc["CA"])),
        ("Lo que entra al fondo (CC)", format_number(calc["CC"])),
        ("Lo que se paga (CP)", format_number(calc["CP"])),
        ("Tasa de esta compra, CC ÷ CP (TC)", format_number(calc["TC"])),
        ("Total del fondo después de la compra, FA + CC (FT)", format_number(calc["FT"])),
        ("Total pagado equivalente, CA + CP (CT)", format_number(calc["CT"])),
    ]
    return render(request, "core/purchase_rate_decision.html", {
        "operation": operation, "fund": calc["fund"], "paid": calc["paid_cur"].code, "got": calc["got_cur"].code,
        "reason": calc["reason"], "rows": rows, "tc": format_number(calc["TC"]), "error": error,
        "manual_rate": request.POST.get("manual_rate", ""),
    })