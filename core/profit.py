from decimal import Decimal, ROUND_HALF_UP
from collections import deque
from django.db.models import Q

from core.models import Currency, Operation
from core.services import convert_amount, convert_amount_from_fund

# La ganancia se expresa en esta moneda. Debe existir con este código en Monedas.
COST_CURRENCY_CODE = "USDT"

ZERO = Decimal("0")
FOUR = Decimal("0.00000001")
# Operaciones donde un cliente paga: solo ellas tienen ganancia.
PROFIT_TYPES = ("recarga", "recarga_internacional", "remesa_transferencia", "remesa_efectivo")


def _result(amount=None, currency=None, note="", incomplete=False):
    if amount is not None:
        amount = amount.quantize(FOUR, rounding=ROUND_HALF_UP)
    return {"amount": amount, "currency": currency, "note": note, "incomplete": incomplete}


def _convert(amount, from_cur, to_cur, fund=None):
    """Usa el resolvedor central con el fondo que corresponde a la conversión."""
    if amount is None or from_cur is None or to_cur is None:
        return None
    converted, _rate, _value = convert_amount(amount, from_cur, to_cur, source_fund=None, target_fund=fund)
    return converted


def _fund_rate_to_usdt(fund):
    """Unidades de moneda del fondo por 1 USDT, mediante el resolvedor común."""
    if fund is None or fund.currency_id is None:
        return None
    usdt = Currency.objects.filter(code=COST_CURRENCY_CODE).first()
    if usdt is None:
        return None
    converted, _reference, _factor = convert_amount(Decimal("1"), usdt, fund.currency, source_fund=None, target_fund=fund)
    if converted is not None:
        return converted
    _converted_reverse, _reference, reverse_factor = convert_amount(Decimal("1"), fund.currency, usdt, source_fund=fund, target_fund=None)
    if reverse_factor is not None and reverse_factor > 0:
        return Decimal("1") / reverse_factor
    return None


def _profit_in_usdt(inflows, outflows):
    """
    Ganancia = entradas - salidas, cada una pasada a USDT con la tasa del fondo al que pertenece.
    inflows / outflows: listas de (monto, fondo). Los fondos en USDT no necesitan tasa.
    """
    usdt = Currency.objects.filter(code=COST_CURRENCY_CODE).first()
    if usdt is None:
        return _result(note=f"No existe la moneda {COST_CURRENCY_CODE}: créala en Configuración > Monedas.")
    missing = []
    total = ZERO
    for sign, flows in ((1, inflows), (-1, outflows)):
        for amount, fund in flows:
            if fund.currency.code == COST_CURRENCY_CODE:
                value = amount
            else:
                converted, _reference, _factor = convert_amount(amount, fund.currency, usdt, source_fund=fund, target_fund=None)
                if converted is None:
                    if fund.name not in missing:
                        missing.append(fund.name)
                    continue
                value = converted
            total += sign * value
    if missing:
        return _result(note=(
            f"No se encontró una conversión aplicable a {COST_CURRENCY_CODE} para: {', '.join(missing)}. "
            f"Revisa las tasas específicas, por modalidad, generales o sus relaciones transitivas."
        ))
    return _result(total, usdt)


def compute_profit(op_type, *, fund_origin, fund_destination, amount_in, amount_out, currency_out,
                   amount_out_converted=None, messaging=None, operator_payment=None):
    """
    Ganancia de una operación en USDT: entrada - salida, con la tasa de cada fondo contra USDT.
      Entra: lo que recibe el fondo que cobra al cliente (+ el cobro de mensajería, si lo hay).
      Sale:  lo que sale del fondo de origen (+ el costo de entrega, si lo hay).
    Las remuneraciones de gestores/operadores se descuentan contablemente al completar su pago,
    no al completar el servicio.
    La ganancia pertenece al fondo que recibe el pago del cliente (el fondo destino).
    messaging: dict con has, amount, currency, fund, converted, delivery_fund, delivery_cost (o None).
    operator_payment: parámetro legado; las remuneraciones ya no forman parte del coste inicial.
    Devuelve {"amount", "currency", "note", "incomplete"}. amount es None si no se puede
    calcular; "incomplete" indica que todavía faltan datos (no es un error).
    """
    if op_type not in PROFIT_TYPES:
        return _result(incomplete=True)
    if not (fund_origin and fund_destination and amount_in and amount_out is not None and currency_out):
        return _result(incomplete=True)

    dest_cur = fund_destination.currency
    entering = amount_out_converted
    if entering is None:
        entering = _convert(amount_out, currency_out, dest_cur, fund_destination)
        if entering is None:
            return _result(note=f"No hay tasa entre {currency_out.code} y {dest_cur.code} en Tasas de cambio.")
    inflows = [(entering, fund_destination)]
    outflows = [(amount_in, fund_origin)]

    if op_type == "remesa_efectivo" and messaging and messaging.get("has"):
        charge = messaging.get("amount")
        if charge:
            fund, cur, converted = messaging.get("fund"), messaging.get("currency"), messaging.get("converted")
            if fund is None:
                return _result(note="Falta el fondo de mensajería para calcular la ganancia.")
            if converted is None:
                converted = charge if cur is None else _convert(charge, cur, fund.currency, fund)
                if converted is None:
                    return _result(note=f"No hay tasa entre {cur.code} y {fund.currency.code} en Tasas de cambio.")
            inflows.append((converted, fund))
        cost = messaging.get("delivery_cost")
        if cost:
            delivery_fund = messaging.get("delivery_fund")
            if delivery_fund is None:
                return _result(note="Falta el fondo del costo de entrega para calcular la ganancia.")
            outflows.append((cost, delivery_fund))

    return _profit_in_usdt(inflows, outflows)


def _messaging_from_cash(cash):
    if cash is None:
        return None
    return {
        "has": cash.has_messaging,
        "amount": cash.messaging_amount,
        "currency": cash.messaging_currency,
        "fund": cash.messaging_fund,
        "converted": cash.messaging_amount_converted,
        "delivery_fund": cash.delivery_fund,
        "delivery_cost": cash.delivery_cost,
    }


def profit_error_for_form(op_type, operation, cleaned_data, messaging_converted):
    """
    Antes de guardar: si la ganancia no se puede calcular por falta de una tasa (o de un dato
    que ella necesita), devuelve el aviso para mostrarlo en el formulario; si no, None.
    """
    messaging = None
    if op_type == "remesa_efectivo" and cleaned_data.get("has_messaging"):
        messaging = {
            "has": True,
            "amount": cleaned_data.get("messaging_amount"),
            "currency": cleaned_data.get("messaging_currency"),
            "fund": cleaned_data.get("messaging_fund"),
            "converted": messaging_converted,
            "delivery_fund": cleaned_data.get("delivery_fund"),
            "delivery_cost": cleaned_data.get("delivery_cost"),
        }
    result = compute_profit(
        op_type,
        fund_origin=operation.fund_origin,
        fund_destination=operation.fund_destination,
        amount_in=operation.amount_in,
        amount_out=operation.amount_out,
        currency_out=operation.currency_out,
        amount_out_converted=operation.amount_out_converted,
        messaging=messaging,
    )
    if result["amount"] is None and not result["incomplete"]:
        return f"No se puede guardar todavía: {result['note']}"
    return None


def update_operation_profit(operation):
    """Calcula y guarda la ganancia o el coste contable de la operación."""
    if operation.type == "pago":
        payment = getattr(operation, "payment", None)
        if operation.status == "completada" and payment and payment.concept == "trabajador" and payment.amount_usdt is not None:
            usdt = Currency.objects.filter(code=COST_CURRENCY_CODE).first()
            result = _result(-payment.amount_usdt, usdt)
            Operation.objects.filter(pk=operation.pk).update(
                profit_amount=result["amount"], profit_currency=result["currency"], profit_note="Pago a gestor/operador"
            )
            operation.profit_amount = result["amount"]
            operation.profit_currency = result["currency"]
            operation.profit_note = "Pago a gestor/operador"
            return result
    result = compute_profit(
        operation.type,
        fund_origin=operation.fund_origin,
        fund_destination=operation.fund_destination,
        amount_in=operation.amount_in,
        amount_out=operation.amount_out,
        currency_out=operation.currency_out,
        amount_out_converted=operation.amount_out_converted,
        messaging=_messaging_from_cash(getattr(operation, "cash_remittance", None)),
    )
    if result["amount"] is not None and operation.type in PROFIT_TYPES:
        deduction = getattr(operation, "worker_payment_deduction_usdt", ZERO) or ZERO
        result = _result(result["amount"] - deduction, result["currency"], result["note"], result["incomplete"])
    Operation.objects.filter(pk=operation.pk).update(
        profit_amount=result["amount"],
        profit_currency=result["currency"],
        profit_note=result["note"][:200],
    )
    operation.profit_amount = result["amount"]
    operation.profit_currency = result["currency"]
    operation.profit_note = result["note"][:200]
    return result