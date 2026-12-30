"""ساخت داده نمونه برای تست فروشگاه.

⚠️ این داده‌ها صرفاً برای ارزیابی امکانات هستند و گزارش‌های مالی
   همچنان از همین داده واقعی دیتابیس محاسبه می‌شوند.

اجرا:  python manage.py seed_demo
"""
import io
import random
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from PIL import Image, ImageDraw

from blog.models import BlogCategory, BlogTag, Post
from brands.models import Brand
from categories.models import Category
from core.models import SiteSetting
from core.utils.text import slugify_persian
from discounts.models import Coupon, GiftCard, PersonalCoupon
from loyalty.models import Tier
from pages.models import Banner, Page, PageSection
from products.models import (
    AttributeType,
    AttributeValue,
    Product,
    ProductImage,
    ProductRelation,
    ProductVariant,
    Tag,
)
from search.models import SearchSynonym
from support.models import CannedResponse, OperatorProfile

FONT_BOLD = "assets/fonts/Vazirmatn-Bold.ttf"

CATEGORIES = [
    ("کالای دیجیتال", ["موبایل", "لپ‌تاپ", "هدفون و دستگیره بازی", "ساعت هوشمند"]),
    ("لوازم خانگی", ["جاروبرقی", "چای‌ساز و کتری برقی", "یخچال و فریزر"]),
    ("مد و پوشاک", ["کفش ورزشی", "تی‌شرت", "ساک و کوله"]),
    ("زیبایی و سلامت", ["عطر و ادکلن", "مراقبت پوست"]),
    ("ورزش و سفر", ["لوازم کمپینگ", "دوچرخه"]),
]

BRANDS = ["ایمن", "تک‌لند", "پارس‌الکترونیک", "آریا استایل", "مدیران شاپ", "ویترین"]
PRODUCT_WORDS = [
    ("موبایل", "گوشی هوشمند مدل X1 ظرفیت ۲۵۶ گیگابایت", 32_500_000, 29_900_000),
    ("موبایل", "گوشی هوشمند سری A صفحه‌نمایش ۶.۷ اینچ", 18_900_000, None),
    ("لپ‌تاپ", "لپ‌تاپ ۱۵ اینچی نسل جدید ۱۶ گیگ رم", 62_000_000, 58_500_000),
    ("هدفون و دستگیره بازی", "هدفون بی‌سیم نویزکنسلینگ", 5_800_000, 4_950_000),
    ("ساعت هوشمند", "ساعت هوشمند ضدآب با پایش سلامت", 4_300_000, None),
    ("جاروبرقی", "جاروبرقی رباتیک هوشمند", 15_800_000, 13_900_000),
    ("چای‌ساز و کتری برقی", "کتری برقی استیل ۱.۷ لیتری", 1_850_000, 1_590_000),
    ("کفش ورزشی", "کفش دویدن نسل جدید", 2_450_000, 1_990_000),
    ("تی‌شرت", "تی‌شرت نخی طرح ساده", 480_000, None),
    ("ساک و کوله", "کوله پشتی ضدآب ۳۰ لیتری", 1_250_000, 990_000),
    ("عطر و ادکلن", "ادکلن مردانه حجم ۱۰۰ میلی‌لیتر", 2_800_000, 2_450_000),
    ("مراقبت پوست", "کرم مرطوب‌کننده ضدآفتاب SPF50", 620_000, None),
    ("لوازم کمپینگ", "چادر مسافرتی ۴ نفره", 3_600_000, 3_190_000),
    ("دوچرخه", "دوچرخه کوهستان سایز ۲۷.۵", 12_800_000, None),
]

PALETTE = ["#0d6b57", "#134e4a", "#b8862f", "#475569", "#7c2d12", "#334155"]


def product_image(title: str, index: int) -> ContentFile:
    """تصویر محصول نمونه با نام و پس‌زمینه رنگی."""
    color = PALETTE[index % len(PALETTE)]
    img = Image.new("RGB", (800, 800), color)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([40, 40, 760, 760], 40, outline=(255, 255, 255), width=3)
    try:
        from PIL import ImageFont

        font_big = ImageFont.truetype(FONT_BOLD, 54)
        font_small = ImageFont.truetype(FONT_BOLD, 30)
        bbox = draw.textbbox((0, 0), "ایمان", font=font_big)
        w = bbox[2] - bbox[0]
        draw.text(((800 - w) / 2, 320), "ایمان", font=font_big, fill=(255, 255, 255))
        words = title[:22]
        bbox2 = draw.textbbox((0, 0), words, font=font_small)
        w2 = bbox2[2] - bbox2[0]
        draw.text(((800 - w2) / 2, 430), words, font=font_small, fill=(230, 230, 230))
    except OSError:
        draw.rectangle([300, 300, 500, 500], outline=(255, 255, 255), width=3)

    buffer = io.BytesIO()
    img.save(buffer, format="WEBP", quality=80)
    return ContentFile(buffer.getvalue(), name=f"demo-{index}.webp")


class Command(BaseCommand):
    help = "ساخت داده نمونه برای ارزیابی فروشگاه (محصولات، دسته‌ها، صفحه اصلی، بلاگ و ...)"

    def handle(self, *args, **options):
        self._settings()
        self._tiers()
        self._catalog()
        self._seo_extras()
        self._marketing()
        self._blog()
        self._homepage()
        self._support()
        self.stdout.write(self.style.SUCCESS(
            "داده نمونه ساخته شد.\n"
            "برای ورود به پنل: python manage.py createsuperuser --email admin@iman.local"
        ))

    def _settings(self):
        SiteSetting.get_settings()
        SiteSetting.objects.filter(pk=1).update(
            footer_text="فروشگاه اینترنتی ایمان؛ خرید آنلاین با ضمانت اصالت، ارسال سریع و پرداخت امن.",
            contact_email="support@iman-shop.ir",
            contact_phone="021-91007053",
            address="تهران، خیابان نمونه، پلاک ۱۲",
            working_hours="شنبه تا پنجشنبه، ۹ تا ۱۸",
        )

    def _tiers(self):
        for index, (name, min_spend, color) in enumerate([
            ("برنزی", 0, "#8d6e63"), ("نقره‌ای", 10_000_000, "#9aa4ae"),
            ("طلایی", 30_000_000, "#d4a24e"), ("الماسی", 100_000_000, "#334155"),
        ]):
            Tier.objects.update_or_create(
                name=name,
                defaults={"min_spend": min_spend, "color_hex": color, "sort_order": index,
                          "benefits": f"مزایای سطح {name} باشگاه مشتریان ایمان"},
            )

    def _catalog(self):
        # دسته‌ها
        parents = {}
        children = {}
        for parent_name, child_names in CATEGORIES:
            parent, _ = Category.objects.update_or_create(
                name=parent_name,
                defaults={"description": f"همه محصولات {parent_name} در ایمان"},
            )
            parents[parent_name] = parent
            for child_name in child_names:
                child, _ = Category.objects.update_or_create(
                    name=child_name, defaults={"parent": parent}
                )
                children[child_name] = child

        # برندها
        brands = {}
        for name in BRANDS:
            brand, _ = Brand.objects.update_or_create(name=name)
            brands[name] = brand

        # ویژگی‌های تنوع
        color_type, _ = AttributeType.objects.update_or_create(
            title="رنگ", defaults={"use_in_variants": True, "sort_order": 1}
        )
        size_type, _ = AttributeType.objects.update_or_create(
            title="سایز", defaults={"use_in_variants": True, "sort_order": 2}
        )
        material_type, _ = AttributeType.objects.update_or_create(
            title="جنس", defaults={"sort_order": 3}
        )
        model_type, _ = AttributeType.objects.update_or_create(
            title="مدل", defaults={"use_in_variants": True, "sort_order": 4}
        )
        color_type.categories.set(list(parents.values()))
        size_type.categories.set(list(parents.values()))

        colors = {}
        for name, hex_code in [("مشکی", "#111827"), ("سفید", "#f9fafb"),
                               ("سبز", "#0d6b57"), ("آبی", "#1d4ed8")]:
            colors[name], _ = AttributeValue.objects.update_or_create(
                type=color_type, value=name, defaults={"color_hex": hex_code}
            )
        sizes = {}
        for name in ["۳۸", "۴۰", "۴۲", "تک سایز"]:
            sizes[name], _ = AttributeValue.objects.update_or_create(type=size_type, value=name)
        for name in ["چرم", "نخی", "پلی‌استر", "فلز"]:
            AttributeValue.objects.update_or_create(type=material_type, value=name)
        for name in ["X1", "Pro", "Classic"]:
            AttributeValue.objects.update_or_create(type=model_type, value=name)

        # محصولات
        tag_map = {}
        for tag_name in ["پرفروش", "جدید", "پیشنهاد ویژه", "ارزان"]:
            tag_map[tag_name], _ = Tag.objects.update_or_create(name=tag_name)

        products = []
        for index, (child_name, title, price, discount) in enumerate(PRODUCT_WORDS):
            category = children[child_name]
            slug = f"p-{index + 1}-{slugify_persian(child_name)}"
            product, created = Product.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": f"{title} ({category.parent.name if category.parent else ''})".strip(),
                    "category": category,
                    "brand": list(brands.values())[index % len(brands)],
                    "kind": Product.KIND_SIMPLE,
                    "price": price,
                    "discount_price": discount,
                    "cost_price": int(price * 0.78),
                    "stock": random.randint(3, 40),
                    "short_description": f"{title} با ضمانت اصالت و ارسال سریع از ایمان.",
                    "description": (
                        f"{title} — انتخابی مطمئن از فروشگاه ایمان.\n\n"
                        "این کالا با ضمانت اصالت، امکان بازگشت تا ۷ روز و ارسال سریع عرضه می‌شود.\n"
                        "برای اطلاعات بیشتر، مشخصات فنی را در تب «مشخصات» ببینید."
                    ),
                    "is_active": True,
                },
            )
            product.tags.set([tag_map["پرفروش"], tag_map["جدید"]])
            if created or not product.images.exists():
                ProductImage.objects.create(
                    product=product, alt=product.name, is_primary=True,
                    image=product_image(title, index),
                )
            products.append(product)

        # یک محصول متغیر: کفش ورزشی با رنگ و سایز
        shoe = products[7]
        shoe.kind = Product.KIND_VARIABLE
        shoe.save()
        if not shoe.variants.exists():
            variant_index = 0
            for color in colors.values():
                for size in sizes.values():
                    variant_index += 1
                    price = 2_450_000 + variant_index * 100_000
                    variant = ProductVariant.objects.update_or_create(
                        product=shoe, sku=f"SHOE-{variant_index:02d}",
                        defaults={
                            "price": price,
                            "discount_price": None if variant_index % 2 else price - 300_000,
                            "stock": random.randint(0, 12),
                            "is_default": variant_index == 1,
                        },
                    )[0]
                    variant.attribute_values.get_or_create(attribute=color_type, value=color)
                    variant.attribute_values.get_or_create(attribute=size_type, value=size)

        # روابط
        for index, product in enumerate(products[:5]):
            for target in products[5:8]:
                kind = ["related", "complementary", "similar"][index % 3]
                ProductRelation.objects.get_or_create(
                    product=product, related=target, kind=kind
                )

    def _seo_extras(self):
        for source, target in [("لپ تاپ", "لپ‌تاپ"), ("گوشی", "موبایل"), ("کیف", "کوله")]:
            SearchSynonym.objects.update_or_create(source=source, defaults={"target": target})

    def _marketing(self):
        Coupon.objects.update_or_create(
            code="NOROOZ1405",
            defaults={
                "kind": "percent", "value": 15, "max_discount": 2_000_000,
                "min_order_amount": 3_000_000,
                "valid_until": timezone.now() + timezone.timedelta(days=90),
                "per_user_limit": 1, "is_active": True, "occasion": "جشنواره نوروز",
            },
        )
        GiftCard.objects.update_or_create(
            code="GIFT-DEMO1234",
            defaults={"initial_amount": 1_000_000, "balance": 1_000_000, "is_active": True},
        )

    def _blog(self):
        category, _ = BlogCategory.objects.update_or_create(
            name="راهنمای خرید", defaults={"description": "نکات کاربردی برای خرید بهتر"}
        )
        author = self._admin()
        tag, _ = BlogTag.objects.update_or_create(name="خرید آنلاین")
        post, _ = Post.objects.update_or_create(
            slug="rahnamaye-kharid-online",
            defaults={
                "title": "راهنمای خرید آنلاین؛ ۷ نکته که باید بدانید",
                "category": category, "author": author,
                "excerpt": "با این هفت نکته، خرید اینترنتی مطمئن و مقرون‌به‌صرفه انجام دهید.",
                "body": (
                    "خرید آنلاین اگر اصولی انجام شود، سریع‌ترین و اقتصادی‌ترین روش خرید است.\n\n"
                    "۱. از فروشگاه‌های معتبر با درگاه پرداخت امن خرید کنید.\n"
                    "۲. نظرات خریداران واقعی را بخوانید.\n"
                    "۳. شرایط بازگشت کالا را بررسی کنید.\n"
                    "۴. قیمت‌ها را با کد تخفیف بهتر کنید.\n"
                    "۵. مشخصات فنی را با نیاز خود تطبیق دهید.\n"
                    "۶. هزینه ارسال را حساب کنید.\n"
                    "۷. از باشگاه مشتریان استفاده کنید."
                ),
                "status": Post.STATUS_PUBLISHED, "published_at": timezone.now(),
            },
        )
        post.tags.set([tag])

    def _homepage(self):
        page, _ = Page.objects.update_or_create(
            slug="home",
            defaults={"title": "صفحه اصلی", "status": Page.STATUS_PUBLISHED},
        )
        if not page.sections.exists():
            PageSection.objects.create(
                page=page, section_type="hero", order=1,
                title="خرید آنلاین با خیال راحت از ایمان",
                subtitle="هزاران کالا با ضمانت اصالت، ارسال سریع و پشتیبانی واقعی — بدون پیامک، فقط اطلاع‌رسانی ایمیلی.",
                button_text="شروع خرید", button_url="/shop/",
            )
            PageSection.objects.create(
                page=page, section_type="features", order=2,
            )
            PageSection.objects.create(
                page=page, section_type="products", order=3,
                title="پرفروش‌ترین‌ها", product_source="bestsellers", product_count=10,
                button_text="مشاهده همه", button_url="/shop/?sort=bestselling",
            )
            PageSection.objects.create(
                page=page, section_type="products", order=4,
                title="جدیدترین محصولات", product_source="newest", product_count=10,
                button_text="مشاهده همه", button_url="/shop/?sort=newest",
            )
            PageSection.objects.create(
                page=page, section_type="categories", order=5, title="خرید بر اساس دسته‌بندی",
            )
            PageSection.objects.create(
                page=page, section_type="cta", order=6,
                title="سؤالی دارید؟",
                subtitle="تیم پشتیبانی ایمان در گفتگوی آنلاین و تیکت‌ها پاسخگوی شماست.",
                button_text="گفتگو با پشتیبانی", button_url="/chat/",
            )

        # صفحات قوانین
        terms, _ = Page.objects.update_or_create(
            slug="terms", defaults={"title": "قوانین و مقررات", "show_in_footer": True,
                                    "status": Page.STATUS_PUBLISHED}
        )
        if not terms.sections.exists():
            PageSection.objects.create(
                page=terms, section_type="rich_text", order=1, title="قوانین و مقررات فروشگاه",
                content=(
                    "۱. ثبت سفارش در فروشگاه ایمان به معنای پذیرش کامل این قوانین است.\n"
                    "۲. قیمت‌ها هنگام ثبت سفارش نهایی و معتبرند.\n"
                    "۳. لغو سفارش تا پیش از ارسال امکان‌پذیر است؛ مبلغ پرداختی به کیف پول بازمی‌گردد.\n"
                    "۴. بازگشت کالا تا ۷ روز پس از تحویل، در صورت سالم بودن بسته‌بندی، مجاز است.\n"
                    "۵. تمام اطلاع‌رسانی‌ها فقط از طریق ایمیل انجام می‌شود.\n"
                    "۶. اطلاعات شخصی کاربران مطابق سیاست حریم خصوصی محافظت می‌شود."
                ),
            )
        privacy, _ = Page.objects.update_or_create(
            slug="privacy", defaults={"title": "حریم خصوصی", "show_in_footer": True,
                                      "status": Page.STATUS_PUBLISHED}
        )
        if not privacy.sections.exists():
            PageSection.objects.create(
                page=privacy, section_type="rich_text", order=1, title="سیاست حریم خصوصی",
                content=(
                    "فروشگاه ایمان به حفاظت از اطلاعات شخصی کاربران متعهد است.\n"
                    "- اطلاعات شما فقط برای پردازش سفارش و اطلاع‌رسانی استفاده می‌شود.\n"
                    "- هیچ اطلاعات کارت بانکی (شامل CVV2) در دیتابیس ذخیره نمی‌شود.\n"
                    "- اطلاع‌رسانی‌ها فقط از طریق ایمیل انجام می‌شود و پیامکی ارسال نمی‌گردد.\n"
                    "- شما هر زمان می‌توانید خروجی اطلاعات خود را دریافت یا حذف آنها را درخواست کنید."
                ),
            )

    def _support(self):
        for title, body, category in [
            ("سلام و خوش‌آمد", "سلام، خوش آمدید! در چه کمکی می‌توانم باشم؟", "general"),
            ("زمان ارسال سفارش", "سفارش‌های پرداخت‌شده تا ۲۴ ساعت کاری آماده و ارسال می‌شوند و کد رهگیری از طریق ایمیل اعلام می‌گردد.", "order"),
            ("مشکل پرداخت", "اگر پرداخت ناموفق بود، مبلغی کسر نشده است؛ می‌توانید از پنل کاربری، سفارش را دوباره پرداخت کنید.", "payment"),
        ]:
            CannedResponse.objects.update_or_create(
                title=title, defaults={"body": body, "category": category}
            )

    def _admin(self):
        from accounts.models import User

        admin = User.objects.filter(is_superuser=True).first()
        if admin:
            return admin
        admin = User.objects.create_superuser(
            email="admin@iman.local", password="admin1234",
            first_name="مدیر", last_name="ایمان",
        )
        OperatorProfile.objects.create(user=admin, is_online=True)
        self.stdout.write("کاربر مدیر نمونه ساخته شد: admin@iman.local / admin1234 (فقط برای توسعه!)")
        return admin
