from decimal import Decimal

from django.contrib.humanize.templatetags.humanize import intcomma
from django.urls import reverse_lazy
from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView

from core.models import (
    RechargeAmount, Promotion, Currency, Fund, TransferRate, TransferRateRoute,
    Province, Municipality, Person, BeneficiaryPhone,
)
from core.forms import (
    RechargeAmountForm, PromotionForm, CurrencyForm, FundForm,
    TransferRateForm, TransferRateRouteForm, ProvinceForm, MunicipalityForm,
    ClientForm, WorkerForm, BeneficiaryPhoneForm,
)


def _format_value(value):
    if value is None or value == "":
        return "—"
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, Decimal):
        return intcomma(value)
    return value


def _cell(obj, getter):
    value = getter(obj) if callable(getter) else getattr(obj, getter)
    return _format_value(value)


def _applicable_labels(obj):
    labels = dict(obj.APPLICABLE_TYPE_CHOICES)
    return ", ".join(labels.get(t, t) for t in obj.get_applicable_types_list()) or "—"


def _short(text, limit=60):
    return (text[:limit] + "…") if len(text) > limit else text


def _model_fields(instance):
    result = []
    for f in instance._meta.concrete_fields:
        if f.name == "id":
            continue
        if f.choices:
            value = getattr(instance, f"get_{f.name}_display")()
        else:
            value = getattr(instance, f.name)
        result.append({"label": f.verbose_name, "value": _format_value(value)})
    return result


class ColumnsListMixin:
    columns = []
    detail_url_name = None

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["headers"] = [header for header, _ in self.columns]
        context["rows"] = [
            {"obj": obj, "cells": [_cell(obj, getter) for _, getter in self.columns]}
            for obj in context["object_list"]
        ]
        context["detail_url_name"] = self.detail_url_name
        return context


# ---- Montos predefinidos ----

class RechargeAmountListView(ColumnsListMixin, ListView):
    model = RechargeAmount
    template_name = "core/catalog_list.html"
    columns = [
        ("Monto", "amount"),
        ("Lado", lambda o: o.get_side_display()),
        ("Aplica a", _applicable_labels),
        ("Activo", "active"),
    ]
    extra_context = {
        "title": "Montos predefinidos",
        "create_url_name": "core:recharge_amount_create",
        "update_url_name": "core:recharge_amount_update",
        "delete_url_name": "core:recharge_amount_delete",
    }


class RechargeAmountCreateView(CreateView):
    model = RechargeAmount
    form_class = RechargeAmountForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:recharge_amount_list")
    extra_context = {"title": "Nuevo monto predefinido"}


class RechargeAmountUpdateView(UpdateView):
    model = RechargeAmount
    form_class = RechargeAmountForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:recharge_amount_list")
    extra_context = {"title": "Editar monto predefinido"}


class RechargeAmountDeleteView(DeleteView):
    model = RechargeAmount
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:recharge_amount_list")
    extra_context = {"list_url_name": "core:recharge_amount_list"}


# ---- Promociones / Bonos ----

class PromotionListView(ColumnsListMixin, ListView):
    model = Promotion
    template_name = "core/catalog_list.html"
    columns = [
        ("Nombre", "name"),
        ("Descripción", lambda o: _short(o.description)),
        ("Aplica a", _applicable_labels),
        ("Monto de bono", "bonus_amount"),
        ("Estado", lambda o: o.get_status_display()),
    ]
    extra_context = {
        "title": "Promociones / Bonos",
        "create_url_name": "core:promotion_create",
        "update_url_name": "core:promotion_update",
        "delete_url_name": "core:promotion_delete",
    }


class PromotionCreateView(CreateView):
    model = Promotion
    form_class = PromotionForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:promotion_list")
    extra_context = {"title": "Nueva promoción / bono"}


class PromotionUpdateView(UpdateView):
    model = Promotion
    form_class = PromotionForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:promotion_list")
    extra_context = {"title": "Editar promoción / bono"}


class PromotionDeleteView(DeleteView):
    model = Promotion
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:promotion_list")
    extra_context = {"list_url_name": "core:promotion_list"}


# ---- Monedas ----

class CurrencyListView(ColumnsListMixin, ListView):
    model = Currency
    template_name = "core/catalog_list.html"
    columns = [
        ("Código", "code"),
        ("Nombre", "name"),
        ("Activa", "active"),
    ]
    extra_context = {
        "title": "Monedas",
        "create_url_name": "core:currency_create",
        "update_url_name": "core:currency_update",
        "delete_url_name": "core:currency_delete",
    }


class CurrencyCreateView(CreateView):
    model = Currency
    form_class = CurrencyForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:currency_list")
    extra_context = {"title": "Nueva moneda"}


class CurrencyUpdateView(UpdateView):
    model = Currency
    form_class = CurrencyForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:currency_list")
    extra_context = {"title": "Editar moneda"}


class CurrencyDeleteView(DeleteView):
    model = Currency
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:currency_list")
    extra_context = {"list_url_name": "core:currency_list"}


# ---- Fondos ----

class FundListView(ColumnsListMixin, ListView):
    model = Fund
    template_name = "core/catalog_list.html"
    detail_url_name = "core:fund_detail"
    columns = [
        ("Nombre", "name"),
        ("Tipo", lambda o: o.get_type_display()),
        ("Moneda", "currency"),
        ("Activo", "active"),
    ]
    extra_context = {
        "title": "Fondos",
        "create_url_name": "core:fund_create",
        "update_url_name": "core:fund_update",
        "delete_url_name": "core:fund_delete",
    }


class FundDetailView(DetailView):
    model = Fund
    template_name = "core/catalog_detail.html"
    extra_context = {
        "title": "Detalle del fondo",
        "list_url_name": "core:fund_list",
        "update_url_name": "core:fund_update",
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["fields"] = _model_fields(self.object)
        return context


class FundCreateView(CreateView):
    model = Fund
    form_class = FundForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:fund_list")
    extra_context = {"title": "Nuevo fondo", "is_fund_form": True}


class FundUpdateView(UpdateView):
    model = Fund
    form_class = FundForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:fund_list")
    extra_context = {"title": "Editar fondo", "is_fund_form": True}


class FundDeleteView(DeleteView):
    model = Fund
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:fund_list")
    extra_context = {"list_url_name": "core:fund_list"}


# ---- Tasas de cambio ----

class TransferRateListView(ColumnsListMixin, ListView):
    model = TransferRate
    template_name = "core/catalog_list.html"
    columns = [
        ("Fondo base", lambda o: o.base_fund.name if o.base_fund_id else "—"),
        ("Modalidad base", lambda o: o.get_base_fund_type_display() if o.base_fund_type else "—"),
        ("Moneda base", "base_currency"),
        ("Fondo cotizado", lambda o: o.fund.name if o.fund_id else "—"),
        ("Modalidad cotizada", lambda o: o.get_fund_type_display() if o.fund_type else "—"),
        ("Moneda cotizada", "quoted_currency"),
        ("Tasa", "rate_value"),
        ("Activa", "active"),
    ]
    extra_context = {
        "title": "Tasas de cambio",
        "create_url_name": "core:transfer_rate_create",
        "update_url_name": "core:transfer_rate_update",
        "delete_url_name": "core:transfer_rate_delete",
    }


class TransferRateCreateView(CreateView):
    model = TransferRate
    form_class = TransferRateForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:transfer_rate_list")
    extra_context = {"title": "Nueva tasa de cambio"}


class TransferRateUpdateView(UpdateView):
    model = TransferRate
    form_class = TransferRateForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:transfer_rate_list")
    extra_context = {"title": "Editar tasa de cambio"}


class TransferRateDeleteView(DeleteView):
    model = TransferRate
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:transfer_rate_list")
    extra_context = {"list_url_name": "core:transfer_rate_list"}


# ---- Rutas de conversión entre tasas ----

def _route_oriented_steps(route):
    """Orienta la secuencia desde el extremo inicial realmente configurado."""
    from decimal import Decimal

    selected = list(route.steps.select_related(
        "rate__base_currency", "rate__quoted_currency",
        "rate__fund", "rate__fund__currency",
        "rate__base_fund", "rate__base_fund__currency",
    ).order_by("position"))
    if not selected:
        return []

    first = selected[0].rate
    # Cuando ambos extremos tienen fondo, el origen es el extremo base.
    # Si solo el cotizado tiene fondo/modalidad, la cadena comienza allí y
    # recorre la primera tasa en sentido inverso.
    if first.base_fund_id or first.base_fund_type:
        current = first.base_currency_id
    elif first.fund_id or first.fund_type:
        current = first.quoted_currency_id
    else:
        current = first.base_currency_id

    result = []
    previous_desc = None

    def descriptor(rate, side):
        fund = rate.base_fund if side == "base" else rate.fund
        modality = rate.base_fund_type if side == "base" else rate.fund_type
        if fund:
            return ("fund", fund.pk, fund.type)
        if modality:
            return ("type", modality, None)
        return ("general", None, None)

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

    for index, step in enumerate(selected):
        rate = step.rate
        if not rate.active or rate.rate_value <= 0:
            return []
        if rate.base_currency_id == current:
            from_side, to_side = "base", "quoted"
            next_id = rate.quoted_currency_id
            factor = rate.rate_value
            from_code, to_code = rate.base_currency.code, rate.quoted_currency.code
        elif rate.quoted_currency_id == current:
            from_side, to_side = "quoted", "base"
            next_id = rate.base_currency_id
            factor = Decimal("1") / rate.rate_value
            from_code, to_code = rate.quoted_currency.code, rate.base_currency.code
        else:
            return []

        from_desc = descriptor(rate, from_side)
        to_desc = descriptor(rate, to_side)
        if index and not compatible(previous_desc, from_desc):
            return []

        base_scope = (
            rate.base_fund.name if rate.base_fund_id
            else rate.get_base_fund_type_display() if rate.base_fund_type
            else "General"
        )
        quoted_scope = (
            rate.fund.name if rate.fund_id
            else rate.get_fund_type_display() if rate.fund_type
            else "General"
        )
        scope = f"Base: {base_scope} | Cotizada: {quoted_scope}"
        result.append({
            "from_id": current,
            "to_id": next_id,
            "factor": factor,
            "direction": f"{from_code} → {to_code}",
            "from_code": from_code,
            "to_code": to_code,
            "scope": scope,
            "rate": rate,
        })
        current = next_id
        previous_desc = to_desc

    return result


def _route_chain_label(route):
    steps = _route_oriented_steps(route)
    return " · ".join(item["direction"] + f" [{item['scope']}]" for item in steps) or "Cadena no válida"


class TransferRateRouteListView(ColumnsListMixin, ListView):
    detail_url_name = "core:transfer_rate_route_detail"
    model = TransferRateRoute
    template_name = "core/catalog_list.html"
    columns = [("Secuencia de tasas", lambda o: _route_chain_label(o)), ("Activa", "active")]
    extra_context = {"title": "Transitividad entre tasas", "create_url_name": "core:transfer_rate_route_create", "update_url_name": "core:transfer_rate_route_update", "delete_url_name": "core:transfer_rate_route_delete"}


def transfer_rate_route_detail_view(request, pk):
    from decimal import Decimal
    from django.shortcuts import get_object_or_404, render
    route = get_object_or_404(TransferRateRoute, pk=pk)
    steps = _route_oriented_steps(route)
    results = []
    for i in range(len(steps)):
        factor = Decimal("1")
        for j in range(i, len(steps)):
            factor *= steps[j]["factor"]
            first, last = steps[i], steps[j]
            results.append({"from": first["from_code"], "to": last["to_code"], "factor": factor,
                            "source_scope": first["scope"], "target_scope": last["scope"]})
            results.append({"from": last["to_code"], "to": first["from_code"], "factor": Decimal("1") / factor,
                            "source_scope": last["scope"], "target_scope": first["scope"]})
    return render(request, "core/transfer_rate_route_detail.html", {"route": route, "steps": steps, "results": results, "final_step": steps[-1] if steps else None})


class TransferRateRouteCreateView(CreateView):
    model = TransferRateRoute
    form_class = TransferRateRouteForm
    template_name = "core/transfer_rate_route_form.html"
    success_url = reverse_lazy("core:transfer_rate_route_list")
    extra_context = {"title": "Nueva transitividad entre fondos"}


class TransferRateRouteUpdateView(UpdateView):
    model = TransferRateRoute
    form_class = TransferRateRouteForm
    template_name = "core/transfer_rate_route_form.html"
    success_url = reverse_lazy("core:transfer_rate_route_list")
    extra_context = {"title": "Editar transitividad"}


class TransferRateRouteDeleteView(DeleteView):
    model = TransferRateRoute
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:transfer_rate_route_list")
    extra_context = {"list_url_name": "core:transfer_rate_route_list"}


# ---- Provincias ----

class ProvinceListView(ColumnsListMixin, ListView):
    model = Province
    template_name = "core/catalog_list.html"
    columns = [("Nombre", "name")]
    extra_context = {
        "title": "Provincias",
        "create_url_name": "core:province_create",
        "update_url_name": "core:province_update",
        "delete_url_name": "core:province_delete",
    }


class ProvinceCreateView(CreateView):
    model = Province
    form_class = ProvinceForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:province_list")
    extra_context = {"title": "Nueva provincia"}


class ProvinceUpdateView(UpdateView):
    model = Province
    form_class = ProvinceForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:province_list")
    extra_context = {"title": "Editar provincia"}


class ProvinceDeleteView(DeleteView):
    model = Province
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:province_list")
    extra_context = {"list_url_name": "core:province_list"}


# ---- Municipios ----

class MunicipalityListView(ColumnsListMixin, ListView):
    model = Municipality
    template_name = "core/catalog_list.html"
    columns = [("Provincia", "province"), ("Nombre", "name")]
    extra_context = {
        "title": "Municipios",
        "create_url_name": "core:municipality_create",
        "update_url_name": "core:municipality_update",
        "delete_url_name": "core:municipality_delete",
    }


class MunicipalityCreateView(CreateView):
    model = Municipality
    form_class = MunicipalityForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:municipality_list")
    extra_context = {"title": "Nuevo municipio"}


class MunicipalityUpdateView(UpdateView):
    model = Municipality
    form_class = MunicipalityForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:municipality_list")
    extra_context = {"title": "Editar municipio"}


class MunicipalityDeleteView(DeleteView):
    model = Municipality
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:municipality_list")
    extra_context = {"list_url_name": "core:municipality_list"}


# ---- Clientes ----

class ClientListView(ColumnsListMixin, ListView):
    model = Person
    template_name = "core/catalog_list.html"
    queryset = Person.objects.filter(role="cliente")
    columns = [
        ("Nombre", "name"),
        ("Tipo", lambda o: o.get_worker_type_display() if o.worker_type else "—"),
        ("Acumulado (USDT)", lambda o: o.accumulated_usdt if o.worker_type in ("gestor", "operador") else "—"),
        ("Teléfono", "phone"),
        ("WhatsApp", "whatsapp"),
        ("Notas", "notes"),
    ]
    extra_context = {
        "title": "Clientes",
        "create_url_name": "core:client_create",
        "update_url_name": "core:client_update",
        "delete_url_name": "core:client_delete",
        "active_nav": "clientes",
    }


class ClientCreateView(CreateView):
    model = Person
    form_class = ClientForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:client_list")
    extra_context = {"title": "Nuevo cliente"}

    def form_valid(self, form):
        form.instance.role = "cliente"
        return super().form_valid(form)


class ClientUpdateView(UpdateView):
    model = Person
    form_class = ClientForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:client_list")
    extra_context = {"title": "Editar cliente"}
    queryset = Person.objects.filter(role="cliente")


class ClientDeleteView(DeleteView):
    model = Person
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:client_list")
    extra_context = {"list_url_name": "core:client_list"}
    queryset = Person.objects.filter(role="cliente")


# ---- Trabajadores ----

class WorkerListView(ColumnsListMixin, ListView):
    model = Person
    template_name = "core/catalog_list.html"
    queryset = Person.objects.filter(role="trabajador")
    columns = [
        ("Nombre", "name"),
        ("Acumulado (USDT)", lambda o: o.accumulated_usdt if o.worker_type in ("gestor", "operador") else "\u00a0"),
        ("Teléfono", "phone"),
        ("WhatsApp", "whatsapp"),
        ("Notas", "notes"),
    ]
    extra_context = {
        "title": "Trabajadores",
        "create_url_name": "core:worker_create",
        "update_url_name": "core:worker_update",
        "delete_url_name": "core:worker_delete",
        "active_nav": "trabajadores",
    }


class WorkerCreateView(CreateView):
    model = Person
    form_class = WorkerForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:worker_list")
    extra_context = {"title": "Nuevo trabajador"}

    def form_valid(self, form):
        form.instance.role = "trabajador"
        return super().form_valid(form)


class WorkerUpdateView(UpdateView):
    model = Person
    form_class = WorkerForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:worker_list")
    extra_context = {"title": "Editar trabajador"}
    queryset = Person.objects.filter(role="trabajador")


class WorkerDeleteView(DeleteView):
    model = Person
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:worker_list")
    extra_context = {"list_url_name": "core:worker_list"}
    queryset = Person.objects.filter(role="trabajador")


# ---- Beneficiarios ----

class BeneficiaryPhoneListView(ColumnsListMixin, ListView):
    model = BeneficiaryPhone
    template_name = "core/catalog_list.html"
    detail_url_name = "core:beneficiary_detail"
    columns = [
        ("Cliente", lambda o: o.client.name),
        ("Nombre", lambda o: f"{o.name} {o.last_name}".strip()),
        ("Teléfono", "phone_number"),
    ]
    extra_context = {
        "title": "Beneficiarios",
        "create_url_name": "core:beneficiary_create",
        "update_url_name": "core:beneficiary_update",
        "delete_url_name": "core:beneficiary_delete",
        "active_nav": "beneficiarios",
    }


class BeneficiaryPhoneDetailView(DetailView):
    model = BeneficiaryPhone
    template_name = "core/catalog_detail.html"
    extra_context = {
        "title": "Detalle del beneficiario",
        "list_url_name": "core:beneficiary_list",
        "update_url_name": "core:beneficiary_update",
        "active_nav": "beneficiarios",
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["fields"] = _model_fields(self.object)
        return context


class BeneficiaryPhoneCreateView(CreateView):
    model = BeneficiaryPhone
    form_class = BeneficiaryPhoneForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:beneficiary_list")
    extra_context = {"title": "Nuevo beneficiario"}


class BeneficiaryPhoneUpdateView(UpdateView):
    model = BeneficiaryPhone
    form_class = BeneficiaryPhoneForm
    template_name = "core/catalog_form.html"
    success_url = reverse_lazy("core:beneficiary_list")
    extra_context = {"title": "Editar beneficiario"}


class BeneficiaryPhoneDeleteView(DeleteView):
    model = BeneficiaryPhone
    template_name = "core/catalog_confirm_delete.html"
    success_url = reverse_lazy("core:beneficiary_list")
    extra_context = {"list_url_name": "core:beneficiary_list"}