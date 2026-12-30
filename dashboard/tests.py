"""تست‌های پنل مدیریت: دسترسی‌ها، RBAC، لاگ فعالیت و خروجی‌ها."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from dashboard.models import AdminActivityLog
from products.models import Product
from categories.models import Category

User = get_user_model()


def _staff_user(email="staff@example.com"):
    return User.objects.create_user(email, "Pass12345", is_staff=True, email_verified=True)


class AccessControlTests(TestCase):
    def test_anonymous_redirected_to_login(self):
        response = self.client.get("/manage/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response["Location"])

    def test_regular_user_forbidden(self):
        User.objects.create_user("normal@example.com", "Pass12345", email_verified=True)
        self.client.login(username="normal@example.com", password="Pass12345")
        response = self.client.get("/manage/")
        self.assertEqual(response.status_code, 403)

    def test_staff_without_permission_gets_403_on_entity(self):
        # staff بدون مجوز products.view_product
        staff = _staff_user(email="staff2@example.com")
        self.client.login(username="staff2@example.com", password="Pass12345")
        response = self.client.get("/manage/products/")
        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_allowed(self):
        staff = _staff_user(email="staff3@example.com")
        permission = Permission.objects.filter(codename="view_product").first()
        staff.user_permissions.add(permission)
        self.client.login(username="staff3@example.com", password="Pass12345")
        response = self.client.get("/manage/products/")
        self.assertEqual(response.status_code, 200)

    def test_superuser_full_access(self):
        User.objects.create_superuser("root@example.com", "RootPass123")
        self.client.login(username="root@example.com", password="RootPass123")
        for url in ["/manage/", "/manage/products/", "/manage/orders/", "/manage/reports/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)


class AuditLogTests(TestCase):
    def test_activity_logged_on_entity_create(self):
        User.objects.create_superuser("root@example.com", "RootPass123")
        self.client.login(username="root@example.com", password="RootPass123")
        category = Category.objects.create(name="دسته لاگ")
        response = self.client.post("/manage/products/add/", {
            "name": "محصول تست لاگ",
            "slug": "test-audit",
            "category": category.pk,
            "kind": "simple",
            "price": 10000,
            "stock": 2,
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(AdminActivityLog.objects.filter(action="create").exists())
        self.assertTrue(Product.objects.filter(slug="test-audit").exists())


class ExportTests(TestCase):
    def setUp(self):
        User.objects.create_superuser("root@example.com", "RootPass123")
        self.client.login(username="root@example.com", password="RootPass123")

    def test_csv_export(self):
        response = self.client.get("/manage/products/?export=csv")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("\ufeff", response.content.decode())  # BOM برای اکسل

    def test_xlsx_export(self):
        response = self.client.get("/manage/products/?export=xlsx")
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml", response["Content-Type"])

    def test_pdf_export(self):
        response = self.client.get("/manage/reports/?export=pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")


class RolesTests(TestCase):
    def test_role_crud_and_permissions(self):
        User.objects.create_superuser("root@example.com", "RootPass123")
        self.client.login(username="root@example.com", password="RootPass123")
        permission = Permission.objects.filter(codename="view_order").first()
        response = self.client.post("/manage/roles/add/", {
            "name": "اپراتور سفارش",
            "perms": [permission.pk],
        })
        self.assertEqual(response.status_code, 302)
        group = Group.objects.get(name="اپراتور سفارش")
        self.assertEqual(group.permissions.count(), 1)

        # اپراتور با این نقش به سفارش‌ها دسترسی دارد
        operator = User.objects.create_user(
            "op@example.com", "Pass12345", is_staff=True, email_verified=True,
        )
        operator.groups.add(group)
        self.client.login(username="op@example.com", password="Pass12345")
        self.assertEqual(self.client.get("/manage/orders/").status_code, 200)
        # ولی به محصولات دسترسی ندارد
        self.assertEqual(self.client.get("/manage/products/").status_code, 403)
