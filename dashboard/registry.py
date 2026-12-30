"""رجیستری موجودیت‌های پنل — پیکربندی یکجا برای لیست‌ها و فرم‌ها."""
from dataclasses import dataclass, field

from django.apps import apps


@dataclass
class EntityConfig:
    """پیکربندی یک موجودیت قابل مدیریت."""

    key: str
    model: type
    title: str
    singular: str
    columns: list = field(default_factory=list)  # [(name, label)]
    search_fields: list = field(default_factory=list)
    filter_fields: list = field(default_factory=list)  # ChoiceField names
    perm_prefix: str = ""
    form_fields: list | None = None
    form_exclude: list | None = None
    default_order: str = "-pk"
    read_only: bool = False
    addable: bool = True
    detail_url: str | None = None    # نام URL ویوی جزئیات اختصاصی
    edit_url: str | None = None      # نام URL ویوی ویرایش اختصاصی
    form_class_path: str | None = None  # مسیر فرم اختصاصی (نقطه‌گذاری)
    exportable: bool = True
    help_text: str = ""

    def get_model(self):
        """مدل را در اولین استفاده از رشته به کلاس تبدیل می‌کند."""
        if isinstance(self.model, str):
            self.model = apps.get_model(self.model)
        return self.model

    def get_form_class(self):
        if self.form_class_path:
            from django.utils.module_loading import import_string

            return import_string(self.form_class_path)
        return None

    def get_perm(self, action: str) -> str | None:
        if not self.perm_prefix or self.read_only:
            return None
        model = self.get_model()
        return f"{self.perm_prefix}.{action}_{model._meta.model_name}"


ENTITIES: dict[str, EntityConfig] = {}


def register(config: EntityConfig):
    ENTITIES[config.key] = config
    return config


# ----------------------------------------------------------------------------
# کاتالوگ
# ----------------------------------------------------------------------------
register(EntityConfig(
    key="products", model="products.Product", title="محصولات", singular="محصول",
    columns=[("name", "نام"), ("category", "دسته"), ("brand", "برند"),
             ("effective_price", "قیمت"), ("total_stock", "موجودی"),
             ("is_active", "فعال"), ("sales_count", "فروش")],
    search_fields=["name", "slug"], filter_fields=["is_active", "kind"],
    perm_prefix="products",
    form_class_path="dashboard.forms.ProductForm",
    edit_url="dashboard:product-edit", detail_url="dashboard:product-edit",
    help_text="برای مدیریت تصاویر، تنوع‌ها، مشخصات و روابط، از تب‌های بالای فرم استفاده کنید.",
))
register(EntityConfig(
    key="categories", model="categories.Category", title="دسته‌بندی‌ها", singular="دسته",
    columns=[("name", "نام"), ("parent", "والد"), ("products_count", "تعداد محصول"),
             ("is_active", "فعال")],
    search_fields=["name", "slug"], filter_fields=["is_active"],
    perm_prefix="categories", form_fields=["name", "slug", "parent", "description",
                                            "image", "is_active", "sort_order",
                                            "meta_title", "meta_description", "noindex"],
))
register(EntityConfig(
    key="brands", model="brands.Brand", title="برندها", singular="برند",
    columns=[("name", "نام"), ("products_count", "تعداد محصول"), ("is_active", "فعال")],
    search_fields=["name", "slug"], filter_fields=["is_active"],
    perm_prefix="brands",
    form_fields=["name", "slug", "logo", "description", "is_active",
                 "meta_title", "meta_description", "noindex"],
))
register(EntityConfig(
    key="tags", model="products.Tag", title="برچسب‌ها", singular="برچسب",
    columns=[("name", "نام"), ("slug", "اسلاگ")],
    search_fields=["name"], perm_prefix="products",
    form_fields=["name", "slug"],
))
register(EntityConfig(
    key="attribute-types", model="products.AttributeType", title="انواع ویژگی",
    singular="نوع ویژگی",
    columns=[("title", "عنوان"), ("use_in_variants", "در تنوع"),
             ("use_in_filters", "در فیلتر"), ("show_in_specs", "در مشخصات")],
    search_fields=["title"], perm_prefix="products",
    form_fields=["title", "unit", "categories", "use_in_variants", "use_in_filters",
                 "show_in_specs", "sort_order"],
))
register(EntityConfig(
    key="attribute-values", model="products.AttributeValue", title="مقادیر ویژگی",
    singular="مقدار ویژگی",
    columns=[("type", "نوع"), ("value", "مقدار"), ("color_hex", "کد رنگ")],
    search_fields=["value"], filter_fields=["type"],
    perm_prefix="products",
    form_fields=["type", "value", "color_hex"],
))

# ----------------------------------------------------------------------------
# فروش و مالی
# ----------------------------------------------------------------------------
register(EntityConfig(
    key="orders", model="orders.Order", title="سفارش‌ها", singular="سفارش",
    columns=[("number", "شماره"), ("user", "مشتری"), ("status_label", "وضعیت"),
             ("total", "مبلغ"), ("total_items_quantity", "اقلام"), ("jcreated", "تاریخ")],
    search_fields=["number", "user__email"], filter_fields=["status", "shipping_method"],
    perm_prefix="orders", detail_url="dashboard:order-detail", addable=False,
))
register(EntityConfig(
    key="payments", model="payments.Payment", title="پرداخت‌ها", singular="پرداخت",
    columns=[("order", "سفارش"), ("amount", "مبلغ"), ("status", "وضعیت"),
             ("track_id", "trackId"), ("ref_number", "مرجع"), ("jcreated", "تاریخ")],
    search_fields=["order__number", "track_id", "ref_number"], filter_fields=["status"],
    perm_prefix="payments", read_only=True, addable=False,
))
register(EntityConfig(
    key="refunds", model="payments.Refund", title="بازپرداخت‌ها", singular="بازپرداخت",
    columns=[("order", "سفارش"), ("amount", "مبلغ"), ("status", "وضعیت"), ("jcreated", "تاریخ")],
    search_fields=["order__number"], filter_fields=["status"],
    perm_prefix="payments", read_only=True, addable=False,
))
register(EntityConfig(
    key="coupons", model="discounts.Coupon", title="کدهای تخفیف", singular="کد تخفیف",
    columns=[("code", "کد"), ("kind_label", "نوع"), ("value", "مقدار"),
             ("used_count", "استفاده"), ("is_active", "فعال")],
    search_fields=["code", "occasion"], filter_fields=["kind", "is_active"],
    perm_prefix="discounts",
    form_fields=["code", "kind", "value", "max_discount", "min_order_amount",
                 "valid_from", "valid_until", "usage_limit", "per_user_limit",
                 "first_purchase_only", "is_active", "occasion", "products", "categories"],
))
register(EntityConfig(
    key="personal-coupons", model="discounts.PersonalCoupon", title="کدهای اختصاصی",
    singular="کد اختصاصی",
    columns=[("code", "کد"), ("user", "کاربر"), ("title", "شرح"),
             ("is_usable", "قابل استفاده")],
    search_fields=["code", "user__email"], filter_fields=["source"],
    perm_prefix="discounts",
    form_fields=["user", "code", "kind", "value", "max_discount", "min_order_amount",
                 "valid_until", "source"],
))
register(EntityConfig(
    key="gift-cards", model="discounts.GiftCard", title="کارت‌های هدیه",
    singular="کارت هدیه",
    columns=[("code", "کد"), ("initial_amount", "مبلغ"), ("balance", "اعتبار"),
             ("redeemed_by", "استفاده‌کننده"), ("is_usable", "قابل استفاده")],
    search_fields=["code"], filter_fields=["is_active"],
    perm_prefix="discounts",
    form_fields=["code", "initial_amount", "balance", "expires_at", "is_active", "message"],
))
register(EntityConfig(
    key="expenses", model="reports.Expense", title="هزینه‌ها", singular="هزینه",
    columns=[("title", "عنوان"), ("amount", "مبلغ"), ("category", "دسته"), ("date", "تاریخ")],
    search_fields=["title", "note"], filter_fields=["category"],
    perm_prefix="reports",
    form_fields=["title", "amount", "category", "date", "note"],
))
register(EntityConfig(
    key="stock-changes", model="products.StockChange", title="تغییرات انبار",
    singular="تغییر انبار",
    columns=[("product", "محصول"), ("delta", "تغییر"), ("reason", "علت"),
             ("created_by", "کاربر"), ("jcreated", "زمان")],
    search_fields=["product__name", "note"], filter_fields=["reason"],
    perm_prefix="products", read_only=True, addable=False,
))

# ----------------------------------------------------------------------------
# کاربران و پشتیبانی
# ----------------------------------------------------------------------------
register(EntityConfig(
    key="users", model="accounts.User", title="کاربران", singular="کاربر",
    columns=[("email", "ایمیل"), ("full_name", "نام"), ("email_verified", "تأیید ایمیل"),
             ("is_staff", "کارمند"), ("jcreated", "عضویت")],
    search_fields=["email", "first_name", "last_name", "phone"],
    filter_fields=["is_staff", "email_verified"],
    perm_prefix="accounts", detail_url="dashboard:user-detail",
    edit_url="dashboard:user-detail",
    form_class_path="dashboard.forms.UserAdminForm",
))
register(EntityConfig(
    key="operators", model="support.OperatorProfile", title="اپراتورها",
    singular="اپراتور",
    columns=[("user", "کاربر"), ("is_online", "آنلاین"), ("max_chats", "حداکثر چت"),
             ("is_support_operator", "پشتیبانی")],
    search_fields=["user__email"], perm_prefix="support",
    form_fields=["user", "is_online", "max_chats", "is_support_operator"],
))
register(EntityConfig(
    key="canned-responses", model="support.CannedResponse", title="پاسخ‌های آماده",
    singular="پاسخ آماده",
    columns=[("title", "عنوان"), ("category", "دسته")],
    search_fields=["title", "body"], filter_fields=["category"],
    perm_prefix="support", form_fields=["title", "body", "category", "is_active"],
))
register(EntityConfig(
    key="tickets", model="support.Ticket", title="تیکت‌ها", singular="تیکت",
    columns=[("code", "کد"), ("subject", "موضوع"), ("user", "کاربر"),
             ("category", "دسته"), ("priority", "اولویت"), ("status", "وضعیت")],
    search_fields=["code", "subject", "user__email"],
    filter_fields=["status", "category", "priority"],
    perm_prefix="support", detail_url="dashboard:ticket-detail", addable=False,
))

# ----------------------------------------------------------------------------
# محتوا و بازاریابی
# ----------------------------------------------------------------------------
register(EntityConfig(
    key="posts", model="blog.Post", title="مقالات", singular="مقاله",
    columns=[("title", "عنوان"), ("category", "دسته"), ("author", "نویسنده"),
             ("status", "وضعیت"), ("jpublished", "انتشار")],
    search_fields=["title", "slug"], filter_fields=["status"],
    perm_prefix="blog",
    form_fields=["title", "slug", "category", "author", "featured_image", "excerpt",
                 "body", "tags", "related_products", "status", "published_at",
                 "meta_title", "meta_description", "noindex", "og_image"],
))
register(EntityConfig(
    key="blog-categories", model="blog.BlogCategory", title="دسته‌های مقالات",
    singular="دسته مقاله",
    columns=[("name", "نام"), ("slug", "اسلاگ")],
    search_fields=["name"], perm_prefix="blog", form_fields=["name", "slug", "description"],
))
register(EntityConfig(
    key="pages", model="pages.Page", title="صفحات", singular="صفحه",
    columns=[("title", "عنوان"), ("slug", "اسلاگ"), ("status", "وضعیت"),
             ("is_landing", "فرود")],
    search_fields=["title", "slug"], filter_fields=["status", "is_landing"],
    perm_prefix="pages", detail_url="dashboard:page-detail",
    edit_url="dashboard:page-edit",
    form_fields=["title", "slug", "status", "published_at", "is_landing",
                 "show_in_footer", "meta_title", "meta_description", "noindex", "og_image"],
))
register(EntityConfig(
    key="banners", model="pages.Banner", title="بنرها", singular="بنر",
    columns=[("title", "عنوان"), ("position", "موقعیت"), ("order", "ترتیب"),
             ("is_active", "فعال")],
    search_fields=["title"], filter_fields=["position", "is_active"],
    perm_prefix="pages",
    form_fields=["title", "image", "url", "alt", "position", "order", "is_active",
                 "starts_at", "ends_at"],
))
register(EntityConfig(
    key="nav-links", model="pages.NavigationLink", title="لینک‌های منو", singular="لینک",
    columns=[("title", "عنوان"), ("url", "آدرس"), ("location", "محل"), ("order", "ترتیب")],
    search_fields=["title", "url"], filter_fields=["location"],
    perm_prefix="pages", form_fields=["title", "url", "location", "order", "is_active"],
))
register(EntityConfig(
    key="campaigns", model="marketing.Campaign", title="کمپین‌های ایمیلی",
    singular="کمپین",
    columns=[("name", "نام"), ("subject", "موضوع"), ("status", "وضعیت"),
             ("sent_count", "ارسال‌شده")],
    search_fields=["name", "subject"], filter_fields=["status", "audience"],
    perm_prefix="marketing",
    form_fields=["name", "subject", "audience", "body", "status", "scheduled_at"],
))
register(EntityConfig(
    key="subscribers", model="marketing.NewsletterSubscriber", title="مشترکین خبرنامه",
    singular="مشترک",
    columns=[("email", "ایمیل"), ("is_confirmed", "تأییدشده"), ("jcreated", "تاریخ")],
    search_fields=["email"], filter_fields=["is_confirmed"],
    perm_prefix="marketing", read_only=True, addable=False,
))
register(EntityConfig(
    key="reviews", model="reviews.Review", title="نظرات", singular="نظر",
    columns=[("product", "محصول"), ("user", "کاربر"), ("rating", "امتیاز"),
             ("status", "وضعیت"), ("jcreated", "تاریخ")],
    search_fields=["product__name", "user__email", "body"],
    filter_fields=["status", "rating"],
    perm_prefix="reviews", detail_url="dashboard:review-detail", addable=False,
))
register(EntityConfig(
    key="questions", model="reviews.Question", title="پرسش‌ها", singular="پرسش",
    columns=[("product", "محصول"), ("user", "کاربر"), ("status", "وضعیت"),
             ("jcreated", "تاریخ")],
    search_fields=["product__name", "user__email", "body"],
    filter_fields=["status"],
    perm_prefix="reviews", detail_url="dashboard:question-detail", addable=False,
))

# ----------------------------------------------------------------------------
# سئو و تنظیمات
# ----------------------------------------------------------------------------
register(EntityConfig(
    key="synonyms", model="search.SearchSynonym", title="مترادف‌های جستجو",
    singular="مترادف",
    columns=[("source", "عبارت"), ("target", "معادل")],
    search_fields=["source", "target"], perm_prefix="search",
    form_fields=["source", "target"],
))
register(EntityConfig(
    key="redirects", model="seo.Redirect", title="ریدایرکت‌ها", singular="ریدایرکت",
    columns=[("old_path", "آدرس قبلی"), ("new_path", "آدرس جدید"),
             ("status_code", "کد"), ("hits", "استفاده")],
    search_fields=["old_path", "new_path"], filter_fields=["status_code", "is_active"],
    perm_prefix="seo", form_fields=["old_path", "new_path", "status_code", "is_active"],
))
register(EntityConfig(
    key="email-logs", model="notifications.EmailLog", title="ایمیل‌های ارسالی",
    singular="ایمیل",
    columns=[("to_email", "گیرنده"), ("template", "قالب"), ("ok", "موفق"),
             ("jcreated", "زمان")],
    search_fields=["to_email", "subject"], filter_fields=["template", "ok"],
    perm_prefix="notifications", read_only=True, addable=False,
))
register(EntityConfig(
    key="search-logs", model="search.SearchQueryLog", title="تاریخچه جستجو",
    singular="جستجو",
    columns=[("query", "عبارت"), ("results_count", "نتایج"), ("jcreated", "زمان")],
    search_fields=["query"], perm_prefix="search", read_only=True, addable=False,
))
register(EntityConfig(
    key="activity-logs", model="dashboard.AdminActivityLog", title="لاگ فعالیت‌ها",
    singular="لاگ",
    columns=[("user", "کاربر"), ("action", "عملیات"), ("model_name", "مدل"),
             ("object_repr", "موضوع"), ("jcreated", "زمان")],
    search_fields=["object_repr", "details", "user__email"], filter_fields=["action"],
    perm_prefix="dashboard", read_only=True, addable=False,
))
register(EntityConfig(
    key="tiers", model="loyalty.Tier", title="سطوح مشتریان", singular="سطح",
    columns=[("name", "نام"), ("min_spend", "حداقل خرید"), ("color_hex", "رنگ")],
    search_fields=["name"], perm_prefix="loyalty",
    form_fields=["name", "min_spend", "color_hex", "benefits", "sort_order"],
))
