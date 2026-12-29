from decimal import Decimal

from django.db.models import Sum, Q

from django.db import transaction
from core.models import Currency, Fund, FundMovement, FundPurchase, TransferFeeRule, Operation, MonthlyTithe

import threading




def get_fund_balance(fund: Fund) -> Decimal:
    """Saldo actual del fondo = suma de entradas - suma de salidas."""
    entradas = fund.movements.filter(direction="entrada").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    salidas = fund.movements.filter(direction="salida").aggregate(total=Sum("amount"))["total"] or Decimal("0")
    return entradas - salidas


def get_monthly_movement_total(fund: Fund, period: str, direction: str) -> Decimal:
    """
    Suma de movimientos de un fondo en un mes especifico, para chequear
    los topes mensuales (monthly_cap_in / monthly_cap_out).
    period formato: 'YYYY-MM'
    """
    total = fund.movements.filter(
        direction=direction,
        date__year=int(period[:4]),
        date__month=int(period[5:7]),
    ).aggregate(total=Sum("amount"))["total"]
    return total or Decimal("0")


def get_remaining_capacity(fund: Fund, period: str) -> dict:
    """Capacidad restante del mes para un fondo (tarjeta/bolsa con tope)."""
    used_in = get_monthly_movement_total(fund, period, "entrada")
    used_out = get_monthly_movement_total(fund, period, "salida")

    remaining_in = (fund.monthly_cap_in - used_in) if fund.monthly_cap_in is not None else None
    remaining_out = (fund.monthly_cap_out - used_out) if fund.monthly_cap_out is not None else None

    return {"remaining_in": remaining_in, "remaining_out": remaining_out}

def get_weighted_average_cost(fund: Fund, up_to_date=None) -> Decimal | None:
    """
    Costo promedio ponderado = SUM(total_cost) / SUM(quantity_acquired).
    up_to_date permite calcularlo "hasta cierta fecha" (para reconstruir
    el costo histórico si hace falta), None = con todas las compras.
    """
    qs = fund.purchases.all()
    if up_to_date:
        qs = qs.filter(date__lte=up_to_date)

    totals = qs.aggregate(total_cost=Sum("total_cost"), total_qty=Sum("quantity_acquired"))
    total_cost = totals["total_cost"] or Decimal("0")
    total_qty = totals["total_qty"] or Decimal("0")

    if total_qty == 0:
        return None  # sin compras registradas todavía, no se puede calcular
    return total_cost / total_qty

from core.models import TransferFeeRule


_warning_queue = threading.local()


def queue_warning(text):
    """Deja un aviso para el usuario; el middleware lo muestra al terminar la petición."""
    if not hasattr(_warning_queue, "items"):
        _warning_queue.items = []
    _warning_queue.items.append(text)


def take_warnings():
    items = getattr(_warning_queue, "items", [])
    _warning_queue.items = []
    return items


class PurchaseRateDecisionNeeded(Exception):
    """La tasa promedio de una compra no se puede calcular: hay que elegir cómo seguir."""

    def __init__(self, operation, calc):
        super().__init__(calc.get("reason", ""))
        self.operation = operation
        self.calc = calc


def format_number(value, places=6):
    if value is None:
        return "—"
    text = f"{value:,.{places}f}".rstrip("0").rstrip(".")
    return text or "0"


def _purchase_rate_scope(operation):
    saved = operation.purchase_calc if isinstance(operation.purchase_calc, dict) else {}
    scope = saved.get("scope", {})
    return {
        "base": scope.get("rate_base_scope", "fondo"),
        "quoted": scope.get("rate_quoted_scope", "fondo"),
    }


def _scope_filters(scope, fund, endpoint):
    if scope == "fondo":
        return {"base_fund" if endpoint == "base" else "fund": fund,
                "base_fund_type" if endpoint == "base" else "fund_type": None}
    if scope == "modalidad":
        return {"base_fund": None, "base_fund_type": fund.type} if endpoint == "base" else {"fund": None, "fund_type": fund.type}
    return {"base_fund": None, "base_fund_type": None} if endpoint == "base" else {"fund": None, "fund_type": None}


def _scope_balance(scope, fund):
    if scope == "fondo":
        return get_fund_balance(fund)
    funds = Fund.objects.filter(currency=fund.currency)
    if scope == "modalidad":
        funds = funds.filter(type=fund.type)
    return sum((get_fund_balance(item) for item in funds), Decimal("0"))


def plan_purchase_rate(operation, choice=None):
    """Calcula el promedio ponderado en el ámbito exacto elegido para ambos extremos."""
    from core.models import TransferRate
    if operation.type != "compra":
        return None
    origin, dest = operation.fund_origin, operation.fund_destination
    cp, cc = operation.amount_in, operation.amount_out
    if not (origin and dest and cp and cc):
        return None
    paid_cur, got_cur = origin.currency, dest.currency
    if paid_cur.pk == got_cur.pk:
        return None
    scopes = _purchase_rate_scope(operation)
    filters = {"base_currency": paid_cur, "quoted_currency": got_cur}
    filters.update(_scope_filters(scopes["base"], origin, "base"))
    filters.update(_scope_filters(scopes["quoted"], dest, "quoted"))
    row = TransferRate.objects.filter(**filters).first()
    fa = _scope_balance(scopes["quoted"], dest)
    tc = cc / cp
    ta = row.rate_value if row and row.active and row.rate_value > 0 else None
    calc = {"FA": fa, "TA": ta, "CA": None, "CC": cc, "CP": cp, "TC": tc,
            "FT": None, "CT": None, "TF": None, "source": "", "reason": "",
            "row": row, "fund": dest, "paid_cur": paid_cur, "got_cur": got_cur,
            "scope": scopes, "rate_filters": filters}
    if ta is None:
        calc["TF"], calc["source"] = tc, "sin_tasa"
    else:
        ca, ft, ct = (fa / ta), (fa + cc), (fa / ta + cp)
        calc.update(CA=ca, FT=ft, CT=ct)
        if ct > 0 and ft > 0:
            calc["TF"], calc["source"] = ft / ct, "promedio"
        else:
            calc["reason"] = (f"El ámbito cotizado seleccionado tiene {format_number(fa)} {got_cur.code} "
                              f"y la tasa actual es 1 {paid_cur.code} = {format_number(ta)} {got_cur.code}. "
                              "El promedio ponderado no produce un valor positivo.")
    if calc["TF"] is None:
        if choice == "tc":
            calc["TF"], calc["source"] = tc, "tc"
        elif isinstance(choice, tuple) and choice[0] == "manual" and choice[1] > 0:
            calc["TF"], calc["source"] = choice[1], "manual"
        else:
            raise PurchaseRateDecisionNeeded(operation, calc)
    return calc


def apply_purchase_rate(operation, calc):
    """Crea/actualiza la tasa seleccionada; conserva solo una instantánea histórica, sin FK."""
    from decimal import ROUND_HALF_UP
    from core.models import TransferRate
    if not calc:
        return None
    tf = calc["TF"].quantize(Decimal("0.0000000001"), rounding=ROUND_HALF_UP)
    if tf <= 0:
        return None
    row = calc["row"]
    existed = row is not None
    old_value, old_active = (row.rate_value, row.active) if existed else (None, None)
    if existed:
        row.rate_value, row.active = tf, True
        row.save()
    else:
        row = TransferRate.objects.create(**calc["rate_filters"], rate_value=tf, active=True)
    operation.purchase_calc = {
        "existed": existed, "old_value": str(old_value) if existed else None,
        "old_active": old_active, "after": str(tf), "source": calc["source"],
        "fund": calc["fund"].name, "paid": calc["paid_cur"].code, "got": calc["got_cur"].code,
        "scope": {"rate_base_scope": calc["scope"]["base"], "rate_quoted_scope": calc["scope"]["quoted"]},
        "FA": format_number(calc["FA"]), "TA": format_number(calc["TA"]),
        "CA": format_number(calc["CA"]), "CC": format_number(calc["CC"]),
        "CP": format_number(calc["CP"]), "TC": format_number(calc["TC"]),
        "FT": format_number(calc["FT"]), "CT": format_number(calc["CT"]), "TF": format_number(tf),
    }
    return row


def revert_purchase_rate(operation):
    """La tasa es independiente de la compra: al cancelar/editar no se revierte ni elimina."""
    return None


def recalculate_worker_accumulations():
    """Reconstruye acumulados y descuentos contables en orden cronológico.

    Los pagos completados consumen primero remuneraciones pendientes antiguas (FIFO).
    Si un pago supera lo acumulado, el exceso queda como saldo negativo y se aplica
    a la ganancia de la siguiente operación de servicio que genere remuneración.
    """
    from datetime import time as time_type
    from core.models import Person, Payment
    from core.profit import update_operation_profit

    service_types = ("recarga", "recarga_internacional", "remesa_efectivo", "remesa_transferencia")
    operations = list(
        Operation.objects.filter(status="completada")
        .select_related("gestor", "topup__operator", "payment__worker")
        .order_by("date", "time", "pk")
    )

    events = []
    for op in operations:
        sort_key = (op.date, op.time or time_type.min, op.pk)
        if op.type in service_types:
            if op.gestor_id and op.gestor_payment_usdt is not None and op.gestor.worker_type == "gestor":
                events.append((sort_key, "service", op.gestor_id, op.gestor_payment_usdt, op))
            topup = getattr(op, "topup", None)
            if topup and topup.operator_id and topup.operator_payment_usdt is not None and topup.operator.worker_type == "operador":
                events.append((sort_key, "service", topup.operator_id, topup.operator_payment_usdt, op))
        payment = getattr(op, "payment", None)
        if payment and payment.concept == "trabajador" and payment.worker_id and payment.amount_usdt is not None:
            if payment.worker.worker_type in ("gestor", "operador"):
                events.append((sort_key, "payment", payment.worker_id, payment.amount_usdt, op))

    events.sort(key=lambda item: (item[0], 0 if item[1] == "service" else 1))
    balances = {}
    pending_lots = {}  # worker_id -> FIFO list of [service_operation_id, unpaid USDT]
    advance_deficits = {}  # worker_id -> payment already made in excess of previous accruals
    deductions = {}

    for _sort_key, kind, worker_id, amount, operation in events:
        amount = amount or Decimal("0")
        balances[worker_id] = balances.get(worker_id, Decimal("0"))
        pending_lots.setdefault(worker_id, [])
        advance_deficits.setdefault(worker_id, Decimal("0"))

        if kind == "service":
            balances[worker_id] += amount
            remaining = amount
            # Un anticipo pagado por encima del acumulado se imputa a esta nueva operación.
            covered = min(advance_deficits[worker_id], remaining)
            if covered > 0:
                deductions[operation.pk] = deductions.get(operation.pk, Decimal("0")) + covered
                advance_deficits[worker_id] -= covered
                remaining -= covered
            if remaining > 0:
                pending_lots[worker_id].append([operation.pk, remaining])
        else:
            balances[worker_id] -= amount
            remaining = amount
            lots = pending_lots[worker_id]
            while remaining > 0 and lots:
                lot_operation_id, lot_amount = lots[0]
                applied = min(remaining, lot_amount)
                deductions[lot_operation_id] = deductions.get(lot_operation_id, Decimal("0")) + applied
                remaining -= applied
                lot_amount -= applied
                if lot_amount <= 0:
                    lots.pop(0)
                else:
                    lots[0][1] = lot_amount
            if remaining > 0:
                advance_deficits[worker_id] += remaining

    # Guardar el descuento distribuido por operación de servicio.
    Operation.objects.update(worker_payment_deduction_usdt=Decimal("0"))
    for operation_id, amount in deductions.items():
        Operation.objects.filter(pk=operation_id).update(worker_payment_deduction_usdt=amount)

    # El acumulado refleja remuneraciones completadas menos pagos completados; puede ser negativo.
    Person.objects.filter(role="trabajador").update(accumulated_usdt=Decimal("0"))
    for worker_id, amount in balances.items():
        Person.objects.filter(pk=worker_id, role="trabajador").update(accumulated_usdt=amount)

    # Recalcular la ganancia individual después de actualizar la distribución.
    for op in operations:
        if op.type in service_types:
            op.worker_payment_deduction_usdt = deductions.get(op.pk, Decimal("0"))
            update_operation_profit(op)


@transaction.atomic
def set_operation_status(operation: Operation, new_status: str, rate_choice=None) -> Operation:
    """
    Cambia el estado de una operación (pendiente/en_proceso/completada/cancelada).
    Los fondos solo se mueven al entrar a 'completada', y se revierten automáticamente (con
    movimientos inversos, sin borrar el historial) si una operación ya completada pasa a otro estado.
    Una Compra que se completa recalcula la tasa del ámbito elegido en ambos extremos; si el promedio
    no es válido lanza PurchaseRateDecisionNeeded salvo que se pase rate_choice. La tasa queda
    independiente de la operación y no se revierte al cancelar o editar la compra.
    Los avisos para el usuario quedan en operation.warnings.
    """
    if new_status not in dict(Operation.STATUS_CHOICES):
        raise ValueError(f"Estado inválido: {new_status}")
    operation.warnings = []

    was_completed = operation.status == "completada"
    will_be_completed = new_status == "completada"

    if not was_completed and will_be_completed:
        # Antes de mover fondos: la tasa se calcula con el saldo que tenía el fondo antes de la compra
        rate_plan = plan_purchase_rate(operation, rate_choice)

        if operation.fund_origin_id and operation.amount_in is not None:
            FundMovement.objects.create(
                fund=operation.fund_origin,
                operation=operation,
                direction="salida",
                amount=operation.amount_in,
                date=operation.date,
            )
        if operation.fund_destination_id and operation.amount_out is not None:
            # Si el pago vino en otra moneda, al fondo entra el monto ya convertido
            amount_entering = (
                operation.amount_out_converted
                if operation.amount_out_converted is not None
                else operation.amount_out
            )
            FundMovement.objects.create(
                fund=operation.fund_destination,
                operation=operation,
                direction="entrada",
                amount=amount_entering,
                date=operation.date,
            )

        # Remesa en efectivo con mensajería: el cargo entra al fondo de mensajería
        # y el costo real de entrega sale del fondo de entrega.
        cash = getattr(operation, "cash_remittance", None)
        if cash is not None and cash.has_messaging:
            if cash.messaging_fund_id and cash.messaging_amount is not None:
                charge = (
                    cash.messaging_amount_converted
                    if cash.messaging_amount_converted is not None
                    else cash.messaging_amount
                )
                FundMovement.objects.create(
                    fund=cash.messaging_fund,
                    operation=operation,
                    direction="entrada",
                    amount=charge,
                    date=operation.date,
                )
            if cash.delivery_fund_id and cash.delivery_cost is not None:
                FundMovement.objects.create(
                    fund=cash.delivery_fund,
                    operation=operation,
                    direction="salida",
                    amount=cash.delivery_cost,
                    date=operation.date,
                )

        # Una Compra completada crea/actualiza la tasa del ámbito elegido (promedio ponderado).
        apply_purchase_rate(operation, rate_plan)

    elif was_completed and not will_be_completed:
        for movement in operation.fund_movements.all():
            reverse_direction = "salida" if movement.direction == "entrada" else "entrada"
            FundMovement.objects.create(
                fund=movement.fund,
                operation=operation,
                direction=reverse_direction,
                amount=movement.amount,
                date=movement.date,
            )
        # La tasa creada/actualizada por una compra es independiente y no se revierte.
        revert_purchase_rate(operation)

    operation.status = new_status
    operation.save()

    # La ganancia se recalcula cada vez que cambia el estado (con las tasas de ese momento)
    from core.profit import update_operation_profit
    update_operation_profit(operation)
    recalculate_worker_accumulations()
    return operation

    # La ganancia se recalcula cada vez que cambia el estado (con la tasa de ese momento)
    from core.profit import update_operation_profit
    update_operation_profit(operation)
    return operation


from core.models import MonthlyTithe


def register_monthly_tithe(period: str, currency: Currency, gross_profit: Decimal, tithe_percent: Decimal = Decimal("10")) -> MonthlyTithe:
    """
    period formato 'YYYY-MM'. gross_profit debe venir ya calculado
    (pendiente: capa de reportes que sume margen de remesas + recargas
    - gastos, por moneda, para ese período).
    """
    tithe_amount = gross_profit * (tithe_percent / Decimal("100"))
    net_profit = gross_profit - tithe_amount

    tithe, _created = MonthlyTithe.objects.update_or_create(
        period=period,
        currency=currency,
        defaults={
            "gross_profit": gross_profit,
            "tithe_percent": tithe_percent,
            "tithe_amount": tithe_amount,
            "net_profit": net_profit,
        },
    )
    return tithe

def _direct_rate(currency_from, currency_to, *, fund=None, fund_type=None, general=False,
                 source_fund=None, target_fund=None):
    """Busca una tasa directa considerando el ámbito independiente de cada extremo."""
    from decimal import Decimal
    from core.models import TransferRate
    from django.db import models

    if fund is not None:
        source_fund = source_fund or fund
        target_fund = target_fund or fund

    def endpoint_score(rate, side, actual_fund):
        configured_fund = rate.base_fund if side == "base" else rate.fund
        configured_type = rate.base_fund_type if side == "base" else rate.fund_type
        if configured_fund is not None:
            return 4 if actual_fund is not None and configured_fund.pk == actual_fund.pk else None
        if configured_type:
            return 2 if actual_fund is not None and configured_type == actual_fund.type else None
        return 0

    candidates = []
    rows = TransferRate.objects.filter(active=True).filter(
        models.Q(base_currency=currency_from, quoted_currency=currency_to) |
        models.Q(base_currency=currency_to, quoted_currency=currency_from)
    ).select_related("base_fund", "fund")
    for row in rows:
        forward = row.base_currency_id == currency_from.pk
        left_side, right_side = ("base", "quoted") if forward else ("quoted", "base")
        left_fund, right_fund = (source_fund, target_fund)
        left_score = endpoint_score(row, left_side, left_fund)
        right_score = endpoint_score(row, right_side, right_fund)
        if left_score is None or right_score is None:
            continue
        score = left_score + right_score
        factor = row.rate_value if forward else (Decimal("1") / row.rate_value)
        # Fund-specific scope outranks modality, which outranks general.
        candidates.append((max(left_score, right_score), score, row.pk, row, factor))
    if not candidates:
        return None, None
    _, _, _, row, factor = sorted(candidates, key=lambda item: (-item[0], -item[1], item[2]))[0]
    return row, factor


def _explicit_route_multiplier(source_fund, target_fund, currency_from, currency_to):
    """Aplica una ruta guardada en ambos sentidos, respetando los ámbitos."""
    from decimal import Decimal
    from django.db.models import Prefetch
    from core.models import TransferRateRoute, TransferRateRouteStep

    if not source_fund or not target_fund:
        return None, None

    if (currency_from.pk != source_fund.currency_id
            or currency_to.pk != target_fund.currency_id):
        return None, None

    def descriptor(rate, side):
        fund = rate.base_fund if side == "base" else rate.fund
        modality = rate.base_fund_type if side == "base" else rate.fund_type

        if fund:
            return ("fund", fund.pk, fund.type)
        if modality:
            return ("type", modality, None)
        return ("general", None, None)

    def applies_to_fund(desc, actual_fund):
        if actual_fund is None:
            return desc[0] == "general"
        if desc[0] == "general":
            return True
        if desc[0] == "fund":
            return desc[1] == actual_fund.pk
        return desc[1] == actual_fund.type

    def compatible(left, right):
        if left[0] == "general" or right[0] == "general":
            return True
        if left[0] == "fund" and right[0] == "fund":
            return left[1] == right[1]
        if left[0] == "fund" and right[0] == "type":
            return left[2] == right[1]
        if left[0] == "type" and right[0] == "fund":
            return right[2] == left[1]
        return left[1] == right[1]

    routes = TransferRateRoute.objects.filter(active=True).prefetch_related(
        Prefetch(
            "steps",
            queryset=TransferRateRouteStep.objects.select_related(
                "rate__base_currency",
                "rate__quoted_currency",
                "rate__fund",
                "rate__base_fund",
            ).order_by("position"),
        )
    ).order_by("pk")

    for route in routes:
        steps = list(route.steps.all())
        if not steps:
            continue

        # Una ruta guardada puede recorrerse en su orden o en el inverso.
        for ordered_steps in (steps, list(reversed(steps))):
            current_id = currency_from.pk
            previous_desc = None
            multiplier = Decimal("1")
            valid = True

            for index, step in enumerate(ordered_steps):
                rate = step.rate

                if not rate.active or rate.rate_value <= 0:
                    valid = False
                    break

                if rate.base_currency_id == current_id:
                    from_side, to_side = "base", "quoted"
                    next_id = rate.quoted_currency_id
                    factor = rate.rate_value
                elif rate.quoted_currency_id == current_id:
                    from_side, to_side = "quoted", "base"
                    next_id = rate.base_currency_id
                    factor = Decimal("1") / rate.rate_value
                else:
                    valid = False
                    break

                from_desc = descriptor(rate, from_side)
                to_desc = descriptor(rate, to_side)

                if index == 0:
                    if not applies_to_fund(from_desc, source_fund):
                        valid = False
                        break
                elif not compatible(previous_desc, from_desc):
                    valid = False
                    break

                if index == len(ordered_steps) - 1:
                    if not applies_to_fund(to_desc, target_fund):
                        valid = False
                        break

                multiplier *= factor
                current_id = next_id
                previous_desc = to_desc

            if valid and current_id == currency_to.pk:
                return route, multiplier

    return None, None

def _transitive_rate_path(
    currency_from,
    currency_to,
    fund=None,
    source_fund=None,
    target_fund=None,
):
    """Busca la cadena activa más corta respetando los ámbitos de cada extremo."""
    from collections import deque
    from decimal import Decimal
    from core.models import TransferRate

    if fund is not None:
        source_fund = source_fund or fund
        target_fund = target_fund or fund

    rates = list(
        TransferRate.objects.filter(
            active=True,
            rate_value__gt=0,
        ).select_related(
            "base_currency",
            "quoted_currency",
            "base_fund",
            "fund",
        )
    )

    def descriptor(rate, side):
        fund_obj = rate.base_fund if side == "base" else rate.fund
        modality = rate.base_fund_type if side == "base" else rate.fund_type

        if fund_obj:
            return ("fund", fund_obj.pk, fund_obj.type)
        if modality:
            return ("type", modality, None)
        return ("general", None, None)

    def applies_to_fund(desc, actual_fund):
        if actual_fund is None:
            return desc[0] == "general"
        if desc[0] == "general":
            return True
        if desc[0] == "fund":
            return desc[1] == actual_fund.pk
        return desc[1] == actual_fund.type

    def compatible(left, right):
        if left[0] == "general" or right[0] == "general":
            return True
        if left[0] == "fund" and right[0] == "fund":
            return left[1] == right[1]
        if left[0] == "fund" and right[0] == "type":
            return left[2] == right[1]
        if left[0] == "type" and right[0] == "fund":
            return right[2] == left[1]
        return left[1] == right[1]

    graph = {}

    for rate in rates:
        graph.setdefault(rate.base_currency_id, []).append(
            (
                rate.quoted_currency_id,
                rate,
                rate.rate_value,
                "base",
                "quoted",
            )
        )
        graph.setdefault(rate.quoted_currency_id, []).append(
            (
                rate.base_currency_id,
                rate,
                Decimal("1") / rate.rate_value,
                "quoted",
                "base",
            )
        )

    # Estado: moneda actual, multiplicador, camino y ámbito del extremo anterior.
    queue = deque([
        (currency_from.pk, Decimal("1"), [], None)
    ])

    visited_depth = {}

    while queue:
        current_id, multiplier, path, previous_desc = queue.popleft()

        for next_id, rate, factor, from_side, to_side in graph.get(current_id, []):
            from_desc = descriptor(rate, from_side)
            to_desc = descriptor(rate, to_side)

            if not path:
                if not applies_to_fund(from_desc, source_fund):
                    continue
            elif not compatible(previous_desc, from_desc):
                continue

            new_path = path + [(rate, factor)]
            new_multiplier = multiplier * factor

            if next_id == currency_to.pk:
                if applies_to_fund(to_desc, target_fund):
                    return new_path, new_multiplier
                continue

            # El ámbito forma parte del estado: llegar a la misma moneda
            # mediante fondos distintos no equivale a llegar al mismo estado.
            state = (next_id, to_desc)
            depth = len(new_path)

            if visited_depth.get(state, 10**9) <= depth:
                continue

            visited_depth[state] = depth
            queue.append(
                (next_id, new_multiplier, new_path, to_desc)
            )

    return None, None


def resolve_conversion_rate(currency_from, currency_to, fund=None, source_fund=None, target_fund=None):
    """Resuelve conversiones con ámbito independiente en origen y destino."""
    from decimal import Decimal

    if currency_from is None or currency_to is None:
        return None, None
    if currency_from.pk == currency_to.pk:
        return None, Decimal("1")

    if fund is not None:
        source_fund = source_fund or fund
        target_fund = target_fund or fund

    rate, factor = _direct_rate(
        currency_from, currency_to, source_fund=source_fund, target_fund=target_fund
    )
    if factor is not None:
        return rate, factor

    if source_fund is not None and target_fund is not None:
        route, factor = _explicit_route_multiplier(source_fund, target_fund, currency_from, currency_to)
        if factor is not None:
            return route, factor

    path, factor = _transitive_rate_path(
        currency_from, currency_to, source_fund=source_fund, target_fund=target_fund
    )
    if factor is not None:
        return path, factor
    return None, None


def convert_amount(amount, currency_from, currency_to, fund=None, source_fund=None, target_fund=None):
    """Conversión común para operaciones, ganancias y remuneraciones.

    `fund` determina las prioridades específicas/modalidad y la ruta transitiva.
    Si se omite, solo se consideran tasas generales. La calculadora conserva su
    implementación independiente y no llama a esta función.
    Devuelve (monto_convertido, referencia_de_tasa_o_ruta, multiplicador).
    """
    if amount is None or currency_from is None or currency_to is None:
        return None, None, None
    reference, factor = resolve_conversion_rate(currency_from, currency_to, fund=fund, source_fund=source_fund, target_fund=target_fund)
    if factor is None:
        return None, None, None
    return amount * factor, reference, factor


def currency_from_id_equal(a, b):
    return a is not None and b is not None and a.pk == b.pk


def convert_amount_from_fund(amount, fund, currency_to):
    """Compatibilidad con llamadas antiguas; delega en el resolvedor central."""
    if fund is None or currency_to is None:
        return None, None, None
    converted, factor_ref, factor = convert_amount(amount, fund.currency, currency_to, fund=fund)
    return converted, factor, factor_ref

