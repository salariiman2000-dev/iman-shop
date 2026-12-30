"""تست سئو: ریدایرکت ۴۰۴، نقشه سایت، robots.txt."""
from django.test import TestCase, override_settings
from django.urls import reverse

from categories.models import Category
from products.models import Product
from seo.models import Redirect


class RedirectTests(TestCase):
    def test_404_follows_redirect(self):
        Redirect.objects.create(
            old_path="/old-address/", new_path="/shop/", status_code=301,
        )
        response = self.client.get("/old-address/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/shop/")

    def test_inactive_redirect_ignored(self):
        Redirect.objects.create(
            old_path="/old/", new_path="/shop/", status_code=301, is_active=False,
        )
        response = self.client.get("/old/")
        self.assertEqual(response.status_code, 404)

    def test_unknown_url_shows_custom_404(self):
        response = self.client.get("/ghjklzxcvbnm/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "۴۰۴", status_code=404)


class SitemapTests(TestCase):
    def test_sitemap_contains_products(self):
        category = Category.objects.create(name="تست نقشه")
        product = Product.objects.create(name="کالای نقشه", price=1, stock=1, category=category)
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, product.get_absolute_url())

    def test_robots_txt(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Disallow: /manage/")


@override_settings(DEBUG=False)
class ProdRobotsTests(TestCase):
    def test_robots_not_disallowing_all_in_prod(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Disallow: /\n")
