"""نقشه سایت (Sitemap) خودکار."""
from django.contrib.sitemaps import Sitemap
from django.urls import reverse
from django.utils import timezone

from blog.models import Post
from brands.models import Brand
from categories.models import Category
from pages.models import Page
from products.models import Product


class BaseSitemap(Sitemap):
    protocol = "https"
    changefreq = "daily"
    priority = 0.8

    def location(self, obj):
        return obj.get_absolute_url()

    def lastmod(self, obj):
        return getattr(obj, "updated_at", None) or timezone.now()


class ProductSitemap(BaseSitemap):
    priority = 0.9
    changefreq = "daily"

    def items(self):
        return Product.objects.filter(is_active=True, noindex=False)


class CategorySitemap(BaseSitemap):
    priority = 0.7
    changefreq = "weekly"

    def items(self):
        return Category.objects.filter(is_active=True, noindex=False)


class BrandSitemap(BaseSitemap):
    priority = 0.6
    changefreq = "weekly"

    def items(self):
        return Brand.objects.filter(is_active=True, noindex=False)


class BlogSitemap(BaseSitemap):
    priority = 0.6
    changefreq = "weekly"

    def items(self):
        return Post.objects.filter(status=Post.STATUS_PUBLISHED, noindex=False)


class PageSitemap(BaseSitemap):
    priority = 0.5
    changefreq = "monthly"

    def items(self):
        return Page.objects.filter(status=Page.STATUS_PUBLISHED, noindex=False)


class StaticSitemap(Sitemap):
    priority = 0.5
    changefreq = "monthly"

    def items(self):
        return ["pages:about", "pages:contact", "pages:developer"]

    def location(self, name):
        return reverse(name)
