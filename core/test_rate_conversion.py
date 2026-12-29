from decimal import Decimal

from django.test import TestCase

from core.models import Currency, Fund, TransferRate, TransferRateRoute, TransferRateRouteStep
from core.forms import TransferRateRouteForm
from core.views_catalogs import _route_oriented_steps
from core.services import resolve_conversion_rate

from datetime import date

from core.models import Operation
from core.services import plan_purchase_rate, apply_purchase_rate

from datetime import date

from core.models import FundMovement, Operation
from core.services import set_operation_status, get_fund_balance

from unittest.mock import patch


class CrossFundTransitivityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usdt = Currency.objects.create(code="USDT", name="Tether")
        cls.usd = Currency.objects.create(code="USD", name="Dólar")
        cls.cup = Currency.objects.create(code="CUP", name="Peso cubano")
        cls.fund_usdt = Fund.objects.create(name="Wallet USDT", type="wallet", currency=cls.usdt)
        cls.fund_usd = Fund.objects.create(name="USD efectivo", type="efectivo", currency=cls.usd)
        cls.fund_cup = Fund.objects.create(name="CUP efectivo", type="efectivo", currency=cls.cup)

    def create_chain(self):
        first = TransferRate.objects.create(
            base_currency=self.usdt,
            quoted_currency=self.usd,
            base_fund=self.fund_usdt,
            fund=self.fund_usd,
            rate_value=Decimal("1.04"),
        )
        second = TransferRate.objects.create(
            base_currency=self.usd,
            quoted_currency=self.cup,
            base_fund=self.fund_usd,
            fund=self.fund_cup,
            rate_value=Decimal("980"),
        )
        return first, second

    def test_transitive_conversion_forward_across_funds(self):
        first, second = self.create_chain()
        reference, factor = resolve_conversion_rate(
            self.usdt, self.cup,
            source_fund=self.fund_usdt,
            target_fund=self.fund_cup,
        )
        self.assertEqual([rate.pk for rate, _ in reference], [first.pk, second.pk])
        self.assertEqual(factor, Decimal("1.04") * Decimal("980"))

    def test_transitive_conversion_reverse_across_funds(self):
        first, second = self.create_chain()
        reference, factor = resolve_conversion_rate(
            self.cup, self.usdt,
            source_fund=self.fund_cup,
            target_fund=self.fund_usdt,
        )
        self.assertEqual([rate.pk for rate, _ in reference], [second.pk, first.pk])
        self.assertAlmostEqual(float(factor), 1 / (980 * 1.04), places=14)

    def test_rejects_incompatible_intermediate_fund(self):
        wrong_usd_fund = Fund.objects.create(
            name="USD otra modalidad", type="tarjeta", currency=self.usd
        )
        TransferRate.objects.create(
            base_currency=self.usdt,
            quoted_currency=self.usd,
            base_fund=self.fund_usdt,
            fund=wrong_usd_fund,
            rate_value=Decimal("1.04"),
        )
        TransferRate.objects.create(
            base_currency=self.usd,
            quoted_currency=self.cup,
            base_fund=self.fund_usd,
            fund=self.fund_cup,
            rate_value=Decimal("980"),
        )
        reference, factor = resolve_conversion_rate(
            self.cup, self.usdt,
            source_fund=self.fund_cup,
            target_fund=self.fund_usdt,
        )
        self.assertIsNone(reference)
        self.assertIsNone(factor)

    def test_saved_route_works_in_both_directions(self):
        first, second = self.create_chain()
        route = TransferRateRoute.objects.create(active=True)
        TransferRateRouteStep.objects.create(route=route, rate=first, position=1)
        TransferRateRouteStep.objects.create(route=route, rate=second, position=2)

        forward_reference, forward_factor = resolve_conversion_rate(
            self.usdt, self.cup,
            source_fund=self.fund_usdt,
            target_fund=self.fund_cup,
        )
        reverse_reference, reverse_factor = resolve_conversion_rate(
            self.cup, self.usdt,
            source_fund=self.fund_cup,
            target_fund=self.fund_usdt,
        )
        self.assertEqual(forward_reference, route)
        self.assertEqual(forward_factor, Decimal("1.04") * Decimal("980"))
        self.assertEqual(reverse_reference, route)
        self.assertAlmostEqual(float(reverse_factor), 1 / (980 * 1.04), places=14)


class ScopedTransitivityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.x = Currency.objects.create(code="AAA", name="Moneda A")
        cls.y = Currency.objects.create(code="BBB", name="Moneda B")
        cls.z = Currency.objects.create(code="CCC", name="Moneda C")

        cls.source = Fund.objects.create(
            name="Fondo origen",
            type="efectivo",
            currency=cls.x,
        )
        cls.target = Fund.objects.create(
            name="Fondo destino",
            type="wallet",
            currency=cls.z,
        )

    def test_general_intermediate_connects_two_specific_funds(self):
        first = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            base_fund=self.source,
            rate_value=Decimal("2"),
        )
        second = TransferRate.objects.create(
            base_currency=self.y,
            quoted_currency=self.z,
            fund=self.target,
            rate_value=Decimal("3"),
        )

        reference, factor = resolve_conversion_rate(
            self.x,
            self.z,
            source_fund=self.source,
            target_fund=self.target,
        )

        self.assertEqual(
            [rate.pk for rate, _ in reference],
            [first.pk, second.pk],
        )
        self.assertEqual(factor, Decimal("6"))

    def test_general_intermediate_connects_two_specific_funds_reverse(self):
        first = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            base_fund=self.source,
            rate_value=Decimal("2"),
        )
        second = TransferRate.objects.create(
            base_currency=self.y,
            quoted_currency=self.z,
            fund=self.target,
            rate_value=Decimal("3"),
        )

        reference, factor = resolve_conversion_rate(
            self.z,
            self.x,
            source_fund=self.target,
            target_fund=self.source,
        )

        self.assertEqual(
            [rate.pk for rate, _ in reference],
            [second.pk, first.pk],
        )
        self.assertAlmostEqual(float(factor), 1 / 6, places=14)

    def test_matching_intermediate_modalities_are_allowed(self):
        first = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            base_fund=self.source,
            fund_type="efectivo",
            rate_value=Decimal("2"),
        )
        second = TransferRate.objects.create(
            base_currency=self.y,
            quoted_currency=self.z,
            base_fund_type="efectivo",
            fund=self.target,
            rate_value=Decimal("3"),
        )

        reference, factor = resolve_conversion_rate(
            self.x,
            self.z,
            source_fund=self.source,
            target_fund=self.target,
        )

        self.assertEqual(
            [rate.pk for rate, _ in reference],
            [first.pk, second.pk],
        )
        self.assertEqual(factor, Decimal("6"))

    def test_incompatible_intermediate_modalities_are_rejected(self):
        first = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            base_fund=self.source,
            fund_type="efectivo",
            rate_value=Decimal("2"),
        )
        second = TransferRate.objects.create(
            base_currency=self.y,
            quoted_currency=self.z,
            base_fund_type="tarjeta",
            fund=self.target,
            rate_value=Decimal("3"),
        )

        reference, factor = resolve_conversion_rate(
            self.x,
            self.z,
            source_fund=self.source,
            target_fund=self.target,
        )

        self.assertIsNone(reference)
        self.assertIsNone(factor)

    def test_direct_rate_priority_specific_modality_general(self):
        other_efectivo = Fund.objects.create(
            name="Otro fondo efectivo",
            type="efectivo",
            currency=self.x,
        )
        tarjeta = Fund.objects.create(
            name="Fondo tarjeta",
            type="tarjeta",
            currency=self.x,
        )

        general = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            rate_value=Decimal("1"),
        )
        modality = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            base_fund_type="efectivo",
            rate_value=Decimal("2"),
        )
        specific = TransferRate.objects.create(
            base_currency=self.x,
            quoted_currency=self.y,
            base_fund=self.source,
            rate_value=Decimal("3"),
        )

        reference, factor = resolve_conversion_rate(
            self.x, self.y, source_fund=self.source
        )
        self.assertEqual(reference, specific)
        self.assertEqual(factor, Decimal("3"))

        reference, factor = resolve_conversion_rate(
            self.x, self.y, source_fund=other_efectivo
        )
        self.assertEqual(reference, modality)
        self.assertEqual(factor, Decimal("2"))

        reference, factor = resolve_conversion_rate(
            self.x, self.y, source_fund=tarjeta
        )
        self.assertEqual(reference, general)
        self.assertEqual(factor, Decimal("1"))



class TransferRateRouteOrientationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.saldo_movil = Currency.objects.create(code="SM", name="Saldo móvil")
        cls.cup_transfer = Currency.objects.create(code="CUP-T", name="CUP transferencia")
        cls.usdt = Currency.objects.create(code="USDT", name="Tether")

        cls.source_fund = Fund.objects.create(
            name="Saldo Móvil origen",
            type="saldo_movil",
            currency=cls.saldo_movil,
        )
        cls.shared_fund = Fund.objects.create(
            name="CUP en Transferencia (Tarjeta)",
            type="tarjeta",
            currency=cls.cup_transfer,
        )

        cls.first_rate = TransferRate.objects.create(
            base_currency=cls.saldo_movil,
            quoted_currency=cls.cup_transfer,
            base_fund=cls.source_fund,
            fund=cls.shared_fund,
            rate_value=Decimal("4.5"),
        )
        cls.second_rate = TransferRate.objects.create(
            base_currency=cls.usdt,
            quoted_currency=cls.cup_transfer,
            fund=cls.shared_fund,
            rate_value=Decimal("1160"),
        )

    def test_route_form_orients_second_rate_in_reverse_and_does_not_use_intermediate_as_target(self):
        form = TransferRateRouteForm(data={
            "active": "on",
            "step_1": str(self.first_rate.pk),
            "step_2": str(self.second_rate.pk),
        })
        self.assertTrue(form.is_valid(), form.errors)

        route = form.save()
        self.assertEqual(route.source_fund_id, self.source_fund.pk)
        self.assertIsNone(route.target_fund_id)

        steps = _route_oriented_steps(route)
        self.assertEqual(len(steps), 2)
        self.assertEqual(
            [(step["from_code"], step["to_code"]) for step in steps],
            [("SM", "CUP-T"), ("CUP-T", "USDT")],
        )
        expected = Decimal("4.5") / Decimal("1160")
        self.assertEqual(steps[0]["factor"] * steps[1]["factor"], expected)

    def test_automatic_transitivity_accepts_the_same_two_rates(self):
        reference, factor = resolve_conversion_rate(
            self.saldo_movil,
            self.usdt,
            source_fund=self.source_fund,
            target_fund=None,
        )
        self.assertEqual(
            [rate.pk for rate, _ in reference],
            [self.first_rate.pk, self.second_rate.pk],
        )
        self.assertEqual(factor, Decimal("4.5") / Decimal("1160"))

    def test_route_form_reorders_selected_rates_and_orients_each_rate(self):
        eur = Currency.objects.create(code="EUR", name="Euro")
        third_rate = TransferRate.objects.create(
            base_currency=self.usdt,
            quoted_currency=eur,
            rate_value=Decimal("0.92"),
        )

        # Se seleccionan deliberadamente en un orden que no forma una cadena:
        # USDT→EUR, SM→CUP-T, USDT→CUP-T. El formulario debe descubrir
        # SM→CUP-T→USDT→EUR e invertir la segunda tasa.
        form = TransferRateRouteForm(data={
            "active": "on",
            "step_1": str(third_rate.pk),
            "step_2": str(self.first_rate.pk),
            "step_3": str(self.second_rate.pk),
        })
        self.assertTrue(form.is_valid(), form.errors)

        route = form.save()
        self.assertEqual(
            list(route.steps.values_list("rate_id", flat=True)),
            [self.first_rate.pk, self.second_rate.pk, third_rate.pk],
        )
        self.assertEqual(route.source_fund_id, self.source_fund.pk)
        self.assertIsNone(route.target_fund_id)

        steps = _route_oriented_steps(route)
        self.assertEqual(
            [(step["from_code"], step["to_code"]) for step in steps],
            [("SM", "CUP-T"), ("CUP-T", "USDT"), ("USDT", "EUR")],
        )
        self.assertEqual(
            steps[0]["factor"] * steps[1]["factor"] * steps[2]["factor"],
            Decimal("4.5") / Decimal("1160") * Decimal("0.92"),
        )

    def test_route_form_rejects_duplicate_rate_selection(self):
        form = TransferRateRouteForm(data={
            "active": "on",
            "step_1": str(self.first_rate.pk),
            "step_2": str(self.first_rate.pk),
        })
        self.assertFalse(form.is_valid())
        self.assertIn("__all__", form.errors)

    def test_route_form_rejects_incompatible_intermediate_scopes(self):
        incompatible = TransferRate.objects.create(
            base_currency=self.cup_transfer,
            quoted_currency=self.usdt,
            base_fund_type="efectivo",
            rate_value=Decimal("1160"),
        )
        form = TransferRateRouteForm(data={
            "active": "on",
            "step_1": str(self.first_rate.pk),
            "step_2": str(incompatible.pk),
        })
        self.assertFalse(form.is_valid())
        self.assertIn("step_2", form.errors)


class PurchaseRateScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usdt = Currency.objects.create(code="USDT", name="Tether")
        cls.cup = Currency.objects.create(code="CUP", name="Peso cubano")

        cls.origin = Fund.objects.create(
            name="Fondo origen",
            type="wallet",
            currency=cls.usdt,
        )
        cls.destination = Fund.objects.create(
            name="Fondo destino",
            type="efectivo",
            currency=cls.cup,
        )

    def make_operation(self, base_scope, quoted_scope):
        return Operation(
            type="compra",
            date=date.today(),
            fund_origin=self.origin,
            fund_destination=self.destination,
            amount_in=Decimal("10"),
            amount_out=Decimal("30"),
            purchase_calc={
                "scope": {
                    "rate_base_scope": base_scope,
                    "rate_quoted_scope": quoted_scope,
                }
            },
        )

    def expected_endpoint(self, scope, fund):
        if scope == "fondo":
            return fund.pk, None
        if scope == "modalidad":
            return None, fund.type
        return None, None

    def test_all_nine_scope_combinations_create_correct_rates(self):
        scopes = ("fondo", "modalidad", "general")

        for base_scope in scopes:
            for quoted_scope in scopes:
                with self.subTest(
                    base=base_scope,
                    quoted=quoted_scope,
                ):
                    TransferRate.objects.all().delete()

                    operation = self.make_operation(
                        base_scope,
                        quoted_scope,
                    )

                    calc = plan_purchase_rate(operation)
                    rate = apply_purchase_rate(operation, calc)

                    expected_base_fund, expected_base_type = (
                        self.expected_endpoint(base_scope, self.origin)
                    )
                    expected_quoted_fund, expected_quoted_type = (
                        self.expected_endpoint(quoted_scope, self.destination)
                    )

                    self.assertEqual(rate.base_currency, self.usdt)
                    self.assertEqual(rate.quoted_currency, self.cup)

                    self.assertEqual(
                        rate.base_fund_id,
                        expected_base_fund,
                    )
                    self.assertEqual(
                        rate.base_fund_type,
                        expected_base_type,
                    )
                    self.assertEqual(
                        rate.fund_id,
                        expected_quoted_fund,
                    )
                    self.assertEqual(
                        rate.fund_type,
                        expected_quoted_type,
                    )

                    self.assertEqual(rate.rate_value, Decimal("3.0000000000"))
                    self.assertTrue(rate.active)

                    self.assertEqual(
                        operation.purchase_calc["scope"],
                        {
                            "rate_base_scope": base_scope,
                            "rate_quoted_scope": quoted_scope,
                        },
                    )

                    self.assertEqual(TransferRate.objects.count(), 1)

    def test_existing_rate_is_updated_without_changing_its_scope(self):
        existing = TransferRate.objects.create(
            base_currency=self.usdt,
            quoted_currency=self.cup,
            base_fund=self.origin,
            fund_type=self.destination.type,
            rate_value=Decimal("1.5"),
            active=True,
        )

        operation = self.make_operation("fondo", "modalidad")

        calc = plan_purchase_rate(operation)
        updated = apply_purchase_rate(operation, calc)

        self.assertEqual(updated.pk, existing.pk)
        self.assertEqual(TransferRate.objects.count(), 1)

        self.assertEqual(updated.base_fund_id, self.origin.pk)
        self.assertIsNone(updated.base_fund_type)

        self.assertIsNone(updated.fund_id)
        self.assertEqual(updated.fund_type, self.destination.type)

        self.assertEqual(updated.rate_value, Decimal("3.0000000000"))
        self.assertTrue(updated.active)



class PurchaseRateLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usdt = Currency.objects.create(code="USDT", name="Tether")
        cls.cup = Currency.objects.create(code="CUP", name="Peso cubano")

        cls.origin = Fund.objects.create(
            name="Origen USDT",
            type="wallet",
            currency=cls.usdt,
        )
        cls.destination = Fund.objects.create(
            name="Destino CUP",
            type="efectivo",
            currency=cls.cup,
        )

    def create_purchase(self):
        operation = Operation.objects.create(
            type="compra",
            date=date.today(),
            status="pendiente",
            fund_origin=self.origin,
            fund_destination=self.destination,
            amount_in=Decimal("10"),
            amount_out=Decimal("30"),
            purchase_calc={
                "scope": {
                    "rate_base_scope": "fondo",
                    "rate_quoted_scope": "fondo",
                }
            },
        )
        return operation

    def test_pending_purchase_does_not_create_rate_or_movements(self):
        operation = self.create_purchase()

        self.assertEqual(TransferRate.objects.count(), 0)
        self.assertEqual(FundMovement.objects.count(), 0)

        self.assertEqual(get_fund_balance(self.origin), Decimal("0"))
        self.assertEqual(get_fund_balance(self.destination), Decimal("0"))

    def test_completing_purchase_creates_rate_and_movements(self):
        operation = self.create_purchase()

        set_operation_status(operation, "completada")

        operation.refresh_from_db()

        self.assertEqual(operation.status, "completada")
        self.assertEqual(TransferRate.objects.count(), 1)
        self.assertEqual(FundMovement.objects.count(), 2)

        rate = TransferRate.objects.get()

        self.assertEqual(rate.base_fund, self.origin)
        self.assertEqual(rate.fund, self.destination)
        self.assertEqual(rate.rate_value, Decimal("3.0000000000"))

        self.assertEqual(
            get_fund_balance(self.origin),
            Decimal("-10"),
        )
        self.assertEqual(
            get_fund_balance(self.destination),
            Decimal("30"),
        )

    def test_completing_twice_does_not_duplicate_movements_or_rates(self):
        operation = self.create_purchase()

        set_operation_status(operation, "completada")
        set_operation_status(operation, "completada")

        self.assertEqual(TransferRate.objects.count(), 1)
        self.assertEqual(FundMovement.objects.count(), 2)

    def test_cancelling_completed_purchase_reverses_movements_but_keeps_rate(self):
        operation = self.create_purchase()

        set_operation_status(operation, "completada")

        rate_before = TransferRate.objects.get()
        value_before = rate_before.rate_value

        set_operation_status(operation, "cancelada")

        operation.refresh_from_db()

        self.assertEqual(operation.status, "cancelada")

        self.assertEqual(TransferRate.objects.count(), 1)

        rate_after = TransferRate.objects.get()
        self.assertEqual(rate_after.pk, rate_before.pk)
        self.assertEqual(rate_after.rate_value, value_before)

        self.assertEqual(FundMovement.objects.count(), 4)

        self.assertEqual(get_fund_balance(self.origin), Decimal("0"))
        self.assertEqual(get_fund_balance(self.destination), Decimal("0"))

    def test_cancelling_pending_purchase_does_not_create_rate_or_movements(self):
        operation = self.create_purchase()

        set_operation_status(operation, "cancelada")

        operation.refresh_from_db()

        self.assertEqual(operation.status, "cancelada")
        self.assertEqual(TransferRate.objects.count(), 0)
        self.assertEqual(FundMovement.objects.count(), 0)
        
        
    @patch(
        "core.services.apply_purchase_rate",
        side_effect=RuntimeError("Error simulado al aplicar la tasa"),
    )
        
    def test_failed_rate_application_rolls_back_all_database_changes(self, mock_apply):
        operation = self.create_purchase()

        with self.assertRaises(RuntimeError):
            set_operation_status(operation, "completada")

        operation.refresh_from_db()

        self.assertEqual(operation.status, "pendiente")
        self.assertEqual(FundMovement.objects.count(), 0)
        self.assertEqual(TransferRate.objects.count(), 0)

        self.assertEqual(get_fund_balance(self.origin), Decimal("0"))
        self.assertEqual(get_fund_balance(self.destination), Decimal("0"))
