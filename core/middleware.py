
from django.contrib import messages

from core.services import PurchaseRateDecisionNeeded, take_warnings


class PurchaseRateMiddleware:
    """
    Si una Compra no puede calcular la tasa promedio de su
    fondo, lleva al usuario a la pantalla donde decide la tasa.

    También muestra los avisos que deja el sistema al cambiar
    estados.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        take_warnings()

        response = self.get_response(request)

        if hasattr(request, "_messages"):
            for text in take_warnings():
                messages.warning(request, text)

        return response

    def process_exception(self, request, exception):
        if isinstance(exception, PurchaseRateDecisionNeeded):
            messages.warning(
                request,
                "La compra quedó guardada como pendiente: "
                "elige la tasa del fondo para completarla."
            )

            return redirect(
                "core:purchase_rate_decision",
                pk=exception.operation.pk
            )

        return None
