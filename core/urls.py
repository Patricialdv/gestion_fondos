from django.urls import path
from core import views
from core import views_catalogs as cat

app_name = "core"

urlpatterns = [
    path("", views.dashboard_view, name="dashboard"),
    path("operaciones/", views.operations_list_view, name="operations_list"),
    path("fondos/<int:fund_id>/operaciones/", views.operations_list_view, name="fund_operations"),
    path("operaciones/nueva/", views.operation_create_view, name="operation_create"),
    path("operaciones/nueva/campos/", views.operation_fields_partial_view, name="operation_fields_partial"),
    path("operaciones/nueva/telefonos-beneficiario/", views.beneficiary_phones_partial_view, name="beneficiary_phones_partial"),
    path("operaciones/nueva/municipios/", views.municipalities_partial_view, name="municipalities_partial"),
    path("operaciones/<int:pk>/estado/", views.operation_update_status_view, name="operation_update_status"),
    path("operaciones/<int:pk>/", views.operation_detail_view, name="operation_detail"),
    path("operaciones/<int:pk>/editar/", views.operation_edit_view, name="operation_edit"),

    path("configuracion/", views.catalogs_index_view, name="catalogs_index"),

    path("configuracion/monedas/", cat.CurrencyListView.as_view(), name="currency_list"),
    path("configuracion/monedas/nueva/", cat.CurrencyCreateView.as_view(), name="currency_create"),
    path("configuracion/monedas/<int:pk>/editar/", cat.CurrencyUpdateView.as_view(), name="currency_update"),
    path("configuracion/monedas/<int:pk>/eliminar/", cat.CurrencyDeleteView.as_view(), name="currency_delete"),

    path("configuracion/fondos/", cat.FundListView.as_view(), name="fund_list"),
    path("configuracion/fondos/nuevo/", cat.FundCreateView.as_view(), name="fund_create"),
    path("configuracion/fondos/<int:pk>/editar/", cat.FundUpdateView.as_view(), name="fund_update"),
    path("configuracion/fondos/<int:pk>/eliminar/", cat.FundDeleteView.as_view(), name="fund_delete"),

    path("configuracion/montos/", cat.RechargeAmountListView.as_view(), name="recharge_amount_list"),
    path("configuracion/montos/nuevo/", cat.RechargeAmountCreateView.as_view(), name="recharge_amount_create"),
    path("configuracion/montos/<int:pk>/editar/", cat.RechargeAmountUpdateView.as_view(), name="recharge_amount_update"),
    path("configuracion/montos/<int:pk>/eliminar/", cat.RechargeAmountDeleteView.as_view(), name="recharge_amount_delete"),

    path("configuracion/promociones/", cat.PromotionListView.as_view(), name="promotion_list"),
    path("configuracion/promociones/nueva/", cat.PromotionCreateView.as_view(), name="promotion_create"),
    path("configuracion/promociones/<int:pk>/editar/", cat.PromotionUpdateView.as_view(), name="promotion_update"),
    path("configuracion/promociones/<int:pk>/eliminar/", cat.PromotionDeleteView.as_view(), name="promotion_delete"),

    path("configuracion/tasas/", cat.TransferRateListView.as_view(), name="transfer_rate_list"),
    path("configuracion/tasas/nueva/", cat.TransferRateCreateView.as_view(), name="transfer_rate_create"),
    path("configuracion/tasas/<int:pk>/editar/", cat.TransferRateUpdateView.as_view(), name="transfer_rate_update"),
    path("configuracion/tasas/<int:pk>/eliminar/", cat.TransferRateDeleteView.as_view(), name="transfer_rate_delete"),
    path("configuracion/rutas-tasas/", cat.TransferRateRouteListView.as_view(), name="transfer_rate_route_list"),
    path("configuracion/rutas-tasas/<int:pk>/detalles/", cat.transfer_rate_route_detail_view, name="transfer_rate_route_detail"),
    path("configuracion/rutas-tasas/nueva/", cat.TransferRateRouteCreateView.as_view(), name="transfer_rate_route_create"),
    path("configuracion/rutas-tasas/<int:pk>/editar/", cat.TransferRateRouteUpdateView.as_view(), name="transfer_rate_route_update"),
    path("configuracion/rutas-tasas/<int:pk>/eliminar/", cat.TransferRateRouteDeleteView.as_view(), name="transfer_rate_route_delete"),

    path("configuracion/provincias/", cat.ProvinceListView.as_view(), name="province_list"),
    path("configuracion/provincias/nueva/", cat.ProvinceCreateView.as_view(), name="province_create"),
    path("configuracion/provincias/<int:pk>/editar/", cat.ProvinceUpdateView.as_view(), name="province_update"),
    path("configuracion/provincias/<int:pk>/eliminar/", cat.ProvinceDeleteView.as_view(), name="province_delete"),

    path("configuracion/municipios/", cat.MunicipalityListView.as_view(), name="municipality_list"),
    path("configuracion/municipios/nuevo/", cat.MunicipalityCreateView.as_view(), name="municipality_create"),
    path("configuracion/municipios/<int:pk>/editar/", cat.MunicipalityUpdateView.as_view(), name="municipality_update"),
    path("configuracion/municipios/<int:pk>/eliminar/", cat.MunicipalityDeleteView.as_view(), name="municipality_delete"),
    
    path("clientes/", cat.ClientListView.as_view(), name="client_list"),
    path("clientes/nuevo/", cat.ClientCreateView.as_view(), name="client_create"),
    path("clientes/<int:pk>/editar/", cat.ClientUpdateView.as_view(), name="client_update"),
    path("clientes/<int:pk>/eliminar/", cat.ClientDeleteView.as_view(), name="client_delete"),

    path("trabajadores/", cat.WorkerListView.as_view(), name="worker_list"),
    path("trabajadores/nuevo/", cat.WorkerCreateView.as_view(), name="worker_create"),
    path("trabajadores/<int:pk>/editar/", cat.WorkerUpdateView.as_view(), name="worker_update"),
    path("trabajadores/<int:pk>/eliminar/", cat.WorkerDeleteView.as_view(), name="worker_delete"),

    path("beneficiarios/", cat.BeneficiaryPhoneListView.as_view(), name="beneficiary_list"),
    path("beneficiarios/nuevo/", cat.BeneficiaryPhoneCreateView.as_view(), name="beneficiary_create"),
    path("beneficiarios/<int:pk>/editar/", cat.BeneficiaryPhoneUpdateView.as_view(), name="beneficiary_update"),
    path("beneficiarios/<int:pk>/eliminar/", cat.BeneficiaryPhoneDeleteView.as_view(), name="beneficiary_delete"),
    
    path("reportes/", views.reports_view, name="reports"),
    
    path("calculadora/", views.rate_calculator_view, name="rate_calculator"),
    path("calculadora/<int:pk>/guardar/", views.rate_quote_update_view, name="rate_quote_update"),
    path("calculadora/<int:pk>/eliminar/", views.rate_quote_delete_view, name="rate_quote_delete"),
    
    
    path("configuracion/fondos/<int:pk>/", cat.FundDetailView.as_view(), name="fund_detail"),
    path("beneficiarios/<int:pk>/", cat.BeneficiaryPhoneDetailView.as_view(), name="beneficiary_detail"),
    path("operaciones/nueva/buscar-beneficiarios/", views.beneficiary_search_view, name="beneficiary_search"),
    
    path("api/municipios/", views.municipalities_json_view, name="municipalities_json"),
    
    path("operaciones/nueva/ganancia/", views.profit_preview_view, name="profit_preview"),
    
    path("operaciones/<int:pk>/tasa-compra/", views.purchase_rate_decision_view, name="purchase_rate_decision"),
    
    path("operaciones/nueva/beneficiarios-del-cliente/", views.client_beneficiaries_view, name="client_beneficiaries"),
]