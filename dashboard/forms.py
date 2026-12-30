"""فرم‌های پنل مدیریت."""
from django import forms
from django.contrib.auth import get_user_model
from django.forms import modelform_factory

from blog.models import Post
from brands.models import Brand
from categories.models import Category
from core.models import SiteSetting
from discounts.models import Coupon, GiftCard, PersonalCoupon
from loyalty.models import Tier
from marketing.models import Campaign
from pages.models import Banner, NavigationLink, Page, PageSection
from products.models import Product, ProductVariant
from reports.models import Expense
from search.models import SearchSynonym
from seo.models import Redirect
from support.models import CannedResponse, OperatorProfile, Ticket
from wallet.models import WalletTransaction

User = get_user_model()


class AdminFormMixin:
    """استایل یکنواخت فرم‌های پنل."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        class_map = {
            "TextInput": "adm-input", "EmailInput": "adm-input",
            "NumberInput": "adm-input", "URLInput": "adm-input",
            "PasswordInput": "adm-input", "DateInput": "adm-input",
            "DateTimeInput": "adm-input", "Textarea": "adm-input adm-textarea",
            "Select": "adm-input", "SelectMultiple": "adm-input adm-select-multi",
            "CheckboxInput": "adm-checkbox", "FileInput": "adm-file",
            "ClearableFileInput": "adm-file",
        }
        for field in self.fields.values():
            css = class_map.get(field.widget.__class__.__name__, "adm-input")
            field.widget.attrs.setdefault("class", css)


def admin_form(model, fields=None, exclude=None):
    """ساخت ModelForm استایل‌دار برای موجودیت‌های ساده."""

    class _StyledBase(AdminFormMixin, forms.ModelForm):
        pass

    return modelform_factory(
        model, form=_StyledBase, fields=fields, exclude=exclude,
    )


# ----------------------------------------------------------------------------
# فرم‌های اختصاصی
# ----------------------------------------------------------------------------
class ProductForm(AdminFormMixin, forms.ModelForm):
    """ویرایش اطلاعات اصلی محصول."""

    class Meta:
        model = Product
        fields = [
            "name", "slug", "category", "brand", "kind",
            "short_description", "description", "tags",
            "price", "discount_price", "cost_price", "stock", "is_active",
            "meta_title", "meta_description", "noindex", "og_image",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slug"].required = False
        self.fields["discount_price"].required = False
        self.fields["cost_price"].required = False
        self.fields["cost_price"].help_text = "برای محاسبه سود در گزارش‌های مالی"
        for name in ("price", "discount_price", "cost_price"):
            self.fields[name].widget.attrs["dir"] = "ltr"

    def clean_discount_price(self):
        value = self.cleaned_data.get("discount_price")
        price = self.cleaned_data.get("price")
        if value and price and value >= price:
            raise forms.ValidationError("قیمت با تخفیف باید کمتر از قیمت اصلی باشد.")
        return value


class VariantForm(AdminFormMixin, forms.ModelForm):
    """تنوع محصول (بدون ویژگی‌ها — در همین فرم انتخاب می‌شوند)."""

    attribute_values = forms.ModelMultipleChoiceField(
        label="ویژگی‌های تنوع (مثلاً رنگ و سایز)",
        queryset=None, required=False,
    )

    class Meta:
        model = ProductVariant
        fields = ["sku", "price", "discount_price", "stock", "is_default", "is_active"]

    def __init__(self, *args, product=None, **kwargs):
        super().__init__(*args, **kwargs)
        if product is not None:
            from django.db.models import Q

            from products.models import AttributeType, AttributeValue

            allowed_types = AttributeType.objects.filter(use_in_variants=True).filter(
                Q(categories__isnull=True) | Q(categories=product.category)
            ).distinct()
            self.fields["attribute_values"].queryset = AttributeValue.objects.filter(
                type__in=allowed_types
            )
            if self.instance and self.instance.pk:
                self.fields["attribute_values"].initial = [
                    av.value_id for av in self.instance.attribute_values.all()
                ]

    def clean(self):
        data = super().clean()
        if data.get("discount_price") and data.get("price") and \
                data["discount_price"] >= data["price"]:
            self.add_error("discount_price", "باید کمتر از قیمت اصلی باشد.")
        return data


class PageSectionForm(AdminFormMixin, forms.ModelForm):
    """بخش صفحه در صفحه‌ساز."""

    class Meta:
        model = PageSection
        fields = [
            "section_type", "title", "subtitle", "content", "image",
            "button_text", "button_url", "link_url",
            "product_source", "category", "products", "product_count",
            "order", "is_active",
        ]
        widgets = {"content": forms.Textarea(attrs={"rows": 6})}


class UserAdminForm(AdminFormMixin, forms.ModelForm):
    """ویرایش کاربر در پنل."""

    password1 = forms.CharField(label="رمز عبور جدید (اختیاری)", required=False,
                               widget=forms.PasswordInput)
    password2 = forms.CharField(label="تکرار رمز عبور", required=False,
                                widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ["email", "first_name", "last_name", "phone", "email_verified",
                  "is_active", "is_staff", "groups"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs["dir"] = "ltr"
        if self.instance and self.instance.is_superuser:
            self.fields["is_staff"].widget.attrs["disabled"] = True

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 or p2:
            if p1 != p2:
                self.add_error("password2", "رمزها یکسان نیستند.")
            else:
                from django.contrib.auth.password_validation import validate_password

                try:
                    validate_password(p1, self.instance)
                except forms.ValidationError as err:
                    self.add_error("password1", err)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        password = self.cleaned_data.get("password1")
        if password:
            user.set_password(password)
        if commit:
            user.save()
            self.save_m2m()
        return user


class OrderStatusForm(AdminFormMixin, forms.Form):
    """تغییر وضعیت سفارش توسط ادمین."""

    status = forms.ChoiceField(label="وضعیت جدید")
    tracking_code = forms.CharField(label="کد رهگیری پستی", max_length=40, required=False)
    note = forms.CharField(label="توضیح (برای مشتری ایمیلی می‌شود)", max_length=300,
                           required=False)

    def __init__(self, *args, order=None, **kwargs):
        super().__init__(*args, **kwargs)
        if order is not None:
            choices = [(value, label) for value, label in Order_status_choices(order)]
            self.fields["status"].choices = choices
            self.fields["tracking_code"].initial = order.tracking_code


def Order_status_choices(order):
    from orders.models import Order

    allowed = [Order.STATUS_PENDING_PAYMENT, Order.STATUS_PAID, Order.STATUS_PROCESSING,
               Order.STATUS_SHIPPED, Order.STATUS_DELIVERED, Order.STATUS_CANCELED,
               Order.STATUS_REFUNDED]
    for value, label in Order.STATUS_CHOICES:
        if value in allowed and value != order.status:
            yield value, label


class WalletCreditForm(AdminFormMixin, forms.Form):
    """شارژ/برداشت کیف پول توسط اپراتور."""

    KIND_CHOICES = [("credit", "افزایش اعتبار"), ("debit", "کاهش اعتبار")]
    amount = forms.IntegerField(label="مبلغ (تومان)", min_value=1000)
    kind = forms.ChoiceField(label="نوع عملیات", choices=KIND_CHOICES)
    description = forms.CharField(label="شرح", max_length=250, required=False)


class RefundForm(AdminFormMixin, forms.Form):
    """ثبت بازپرداخت."""

    amount = forms.IntegerField(label="مبلغ (تومان)", min_value=1000)
    note = forms.CharField(label="توضیح", max_length=300, required=False)
