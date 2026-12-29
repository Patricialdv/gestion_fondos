from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from core.models import (
    Currency, Person, Provider, Fund, TransferFeeRule,
    Operation, FundMovement, FundPurchase,
    Remittance, Topup, Payment, MonthlyTithe,
    RechargeAmount, Promotion, InternationalTopup,
    BeneficiaryPhone, TransferRate, Province, Municipality, CashRemittance,
)

User = get_user_model()

try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class RestrictedUserAdmin(UserAdmin):
    """The production installation is intended for two named people only."""
    def has_add_permission(self, request):
        return super().has_add_permission(request) and User.objects.count() < 2

    def has_delete_permission(self, request, obj=None):
        # Account removal remains available to the administrator; a replacement
        # can then be created while the total remains capped at two.
        return super().has_delete_permission(request, obj)

admin.site.site_header = "Administración de Gestión de Fondos"
admin.site.site_title = "Gestión de Fondos"
admin.site.index_title = "Administración"

admin.site.register(Currency)
@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    readonly_fields = ("accumulated_usdt", "created_at")
    list_display = ("name", "role", "worker_type", "accumulated_usdt")
    list_filter = ("role", "worker_type")

admin.site.register(Provider)
admin.site.register(Fund)
admin.site.register(TransferFeeRule)
admin.site.register(Operation)
admin.site.register(FundMovement)
admin.site.register(FundPurchase)
admin.site.register(Remittance)
admin.site.register(Topup)
admin.site.register(Payment)
admin.site.register(MonthlyTithe)
admin.site.register(RechargeAmount)
admin.site.register(Promotion)
admin.site.register(InternationalTopup)
admin.site.register(BeneficiaryPhone)
admin.site.register(TransferRate)
admin.site.register(Province)
admin.site.register(Municipality)
admin.site.register(CashRemittance)
