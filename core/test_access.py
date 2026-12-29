from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.test import RequestFactory, TestCase
from django.urls import reverse

from core.access import RequireLoginMiddleware

User = get_user_model()


class RequireLoginMiddlewareTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.middleware = RequireLoginMiddleware(lambda request: None)

    def test_anonymous_user_is_redirected_from_application(self):
        request = self.factory.get("/operaciones/")
        request.user = AnonymousUser()
        response = self.middleware(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/login/?next=/operaciones/")

    def test_login_page_is_public(self):
        request = self.factory.get(reverse("login"))
        request.user = AnonymousUser()
        self.assertIsNone(self.middleware(request))

    def test_admin_login_page_is_public(self):
        request = self.factory.get(reverse("admin:login"))
        request.user = AnonymousUser()
        self.assertIsNone(self.middleware(request))

    def test_authenticated_user_can_reach_application(self):
        request = self.factory.get("/operaciones/")
        request.user = User(username="persona1")
        self.assertIsNone(self.middleware(request))


class MaximumTwoAccountsTests(TestCase):
    def test_admin_cannot_add_a_third_user(self):
        admin_user = User.objects.create_superuser(username="admin", password="test-password", email="admin@example.com")
        User.objects.create_user(username="persona2", password="test-password")
        model_admin = admin.site._registry[User]
        request = RequestFactory().get("/admin/auth/user/add/")
        request.user = admin_user
        self.assertFalse(model_admin.has_add_permission(request))

    def test_admin_can_add_second_user(self):
        admin_user = User.objects.create_superuser(username="admin", password="test-password", email="admin@example.com")
        model_admin = admin.site._registry[User]
        request = RequestFactory().get("/admin/auth/user/add/")
        request.user = admin_user
        self.assertTrue(model_admin.has_add_permission(request))
