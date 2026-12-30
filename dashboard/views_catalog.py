"""مدیریت کاتالوگ: صفحات اختصاصی محصول و بخش‌های صفحه‌ساز."""
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from pages.models import Page, PageSection
from products.models import (
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductRelation,
    ProductVariant,
    StockChange,
)

from .audit import log_activity
from .forms import PageSectionForm, VariantForm
from .permissions import staff_required


def _get_product(pk) -> Product:
    return get_object_or_404(
        Product.objects.select_related("category", "brand")
        .prefetch_related("images", "variants", "attribute_values__value"),
        pk=pk,
    )


# ----------------------------------------------------------------------------
# تصاویر محصول
# ----------------------------------------------------------------------------
@staff_required(perm="products.change_product")
@require_http_methods(["GET", "POST"])
def product_images(request, pk):
    product = _get_product(pk)
    if request.method == "POST":
        files = request.FILES.getlist("images")
        alt = request.POST.get("alt", "")
        count = 0
        for file in files[:10]:
            try:
                ProductImage.objects.create(
                    product=product, image=file, alt=alt or product.name,
                )
                count += 1
            except Exception:
                messages.error(request, f"فایل «{file.name}» معتبر نیست و نادیده گرفته شد.")
        if count:
            log_activity(request, "update", obj=product,
                         details=f"افزودن {count} تصویر")
            messages.success(request, f"{count} تصویر اضافه شد.")
        return redirect("dashboard:product-images", pk=pk)

    return render(request, "dashboard/product/images.html", {"product": product})


@staff_required(perm="products.change_product")
@require_POST
def product_image_delete(request, pk, image_id):
    product = _get_product(pk)
    image = get_object_or_404(ProductImage, pk=image_id, product=product)
    image.delete()
    log_activity(request, "delete", obj=product, details=f"حذف تصویر {image_id}")
    return redirect("dashboard:product-images", pk=pk)


@staff_required(perm="products.change_product")
@require_POST
def product_image_primary(request, pk, image_id):
    product = _get_product(pk)
    image = get_object_or_404(ProductImage, pk=image_id, product=product)
    ProductImage.objects.filter(product=product).update(is_primary=False)
    image.is_primary = True
    image.save(update_fields=["is_primary"])
    messages.success(request, "تصویر اصلی بروزرسانی شد.")
    return redirect("dashboard:product-images", pk=pk)


# ----------------------------------------------------------------------------
# تنوع‌های محصول
# ----------------------------------------------------------------------------
@staff_required(perm="products.change_product")
@require_http_methods(["GET", "POST"])
def product_variant_add(request, pk):
    product = _get_product(pk)
    form = VariantForm(request.POST or None, product=product)
    if request.method == "POST" and form.is_valid():
        variant = form.save(commit=False)
        variant.product = product
        variant.save()
        for value in form.cleaned_data.get("attribute_values") or []:
            variant.attribute_values.create(attribute=value.type, value=value)
        log_activity(request, "create", obj=variant, details="ایجاد تنوع")
        messages.success(request, "تنوع جدید ساخته شد.")
        return redirect("dashboard:product-variants", pk=pk)

    return render(request, "dashboard/product/variant_form.html", {
        "product": product, "form": form, "variant": None,
        "title": f"افزودن تنوع به {product.name}",
    })


@staff_required(perm="products.change_product")
@require_http_methods(["GET", "POST"])
def product_variant_edit(request, pk, variant_id):
    product = _get_product(pk)
    variant = get_object_or_404(ProductVariant, pk=variant_id, product=product)
    form = VariantForm(request.POST or None, instance=variant, product=product)
    if request.method == "POST" and form.is_valid():
        variant = form.save()
        values = form.cleaned_data.get("attribute_values") or []
        variant.attribute_values.all().delete()
        for value in values:
            variant.attribute_values.create(attribute=value.type, value=value)
        log_activity(request, "update", obj=variant, details="ویرایش تنوع")
        messages.success(request, "تنوع بروزرسانی شد.")
        return redirect("dashboard:product-variants", pk=pk)

    return render(request, "dashboard/product/variant_form.html", {
        "product": product, "form": form, "variant": variant,
        "title": f"ویرایش تنوع {variant.sku}",
    })


@staff_required(perm="products.change_product")
@require_POST
def product_variant_delete(request, pk, variant_id):
    product = _get_product(pk)
    variant = get_object_or_404(ProductVariant, pk=variant_id, product=product)
    if variant.order_items.exists():
        messages.error(request, "این تنوع در سفارش‌ها استفاده شده و حذف نمی‌شود؛ می‌توانید غیرفعالش کنید.")
        return redirect("dashboard:product-variants", pk=pk)
    variant.delete()
    log_activity(request, "delete", obj=product, details=f"حذف تنوع {variant.sku}")
    return redirect("dashboard:product-variants", pk=pk)


@staff_required(perm="products.change_product")
@require_GET
def product_variants(request, pk):
    product = _get_product(pk)
    return render(request, "dashboard/product/variants.html", {"product": product})


# ----------------------------------------------------------------------------
# مشخصات و روابط محصول
# ----------------------------------------------------------------------------
@staff_required(perm="products.change_product")
@require_http_methods(["GET", "POST"])
def product_specs(request, pk):
    product = _get_product(pk)
    from products.models import AttributeType

    applicable_types = AttributeType.objects.filter(show_in_specs=True).filter(
        Q(categories__isnull=True) | Q(categories=product.category)
    ).distinct()

    if request.method == "POST":
        ProductAttributeValue.objects.filter(product=product).delete()
        for attr_type in applicable_types:
            value_id = request.POST.get(f"attr_{attr_type.pk}")
            if value_id:
                from products.models import AttributeValue

                value = AttributeValue.objects.filter(
                    pk=value_id, type=attr_type
                ).first()
                if value:
                    ProductAttributeValue.objects.create(
                        product=product, attribute=attr_type, value=value
                    )
        log_activity(request, "update", obj=product, details="بروزرسانی مشخصات")
        messages.success(request, "مشخصات محصول ذخیره شد.")
        return redirect("dashboard:product-specs", pk=pk)

    current = {av.attribute_id: av.value_id for av in product.attribute_values.all()}
    return render(request, "dashboard/product/specs.html", {
        "product": product,
        "types": applicable_types,
        "current": current,
    })


@staff_required(perm="products.change_product")
@require_http_methods(["GET", "POST"])
def product_relations(request, pk):
    product = _get_product(pk)

    def _current(kind):
        return Product.objects.filter(
            relations_from__product=product, relations_from__kind=kind
        )

    if request.method == "POST":
        from products.models import Product as P

        for kind, label in ProductRelation.KIND_CHOICES:
            ProductRelation.objects.filter(product=product, kind=kind).delete()
            ids = request.POST.getlist(f"rel_{kind}")
            for target in P.objects.filter(pk__in=[i for i in ids if i.isdigit()],
                                           is_active=True).exclude(pk=product.pk):
                ProductRelation.objects.create(product=product, related=target, kind=kind)
        log_activity(request, "update", obj=product, details="بروزرسانی روابط")
        messages.success(request, "روابط محصول ذخیره شد.")
        return redirect("dashboard:product-relations", pk=pk)

    return render(request, "dashboard/product/relations.html", {
        "product": product,
        "related": _current("related"),
        "complementary": _current("complementary"),
        "similar": _current("similar"),
        "all_products": Product.objects.filter(is_active=True).order_by("name").only("name"),
    })


@staff_required(perm="products.change_product")
@require_http_methods(["GET", "POST"])
def product_stock(request, pk):
    """اصلاح دستی موجودی با ثبت در تاریخچه انبار."""
    product = _get_product(pk)
    if request.method == "POST":
        try:
            delta = int(request.POST.get("delta", "0"))
        except ValueError:
            delta = 0
        variant_id = request.POST.get("variant_id")
        if delta:
            if variant_id:
                variant = product.variants.filter(pk=variant_id).first()
                if variant:
                    variant.stock = max(0, variant.stock + delta)
                    variant.save(update_fields=["stock"])
                    StockChange.log(product=product, variant=variant, delta=delta,
                                    reason="adjust", note="اصلاح دستی",
                                    user=request.user)
            else:
                product.stock = max(0, product.stock + delta)
                product.save(update_fields=["stock"])
                StockChange.log(product=product, delta=delta, reason="adjust",
                                note="اصلاح دستی", user=request.user)
            log_activity(request, "update", obj=product, details=f"اصلاح موجودی {delta:+d}")
            messages.success(request, "موجودی اصلاح و ثبت شد.")
        return redirect("dashboard:product-stock", pk=pk)

    return render(request, "dashboard/product/stock.html", {
        "product": product,
        "changes": product.stock_changes.select_related("variant")[:30],
    })


# ----------------------------------------------------------------------------
# صفحه‌ساز: مدیریت بخش‌های صفحه
# ----------------------------------------------------------------------------
@staff_required(perm="pages.change_page")
@require_GET
def page_detail(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    return render(request, "dashboard/page/sections.html", {
        "page": page,
        "sections": page.sections.select_related("category").order_by("order", "id"),
    })


@staff_required(perm="pages.change_page")
@require_http_methods(["GET", "POST"])
def page_section_add(request, page_id):
    page = get_object_or_404(Page, pk=page_id)
    form = PageSectionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        section = form.save(commit=False)
        section.page = page
        section.save()
        form.save_m2m()
        log_activity(request, "create", obj=section,
                     details=f"افزودن بخش به صفحه {page.slug}")
        messages.success(request, "بخش جدید اضافه شد.")
        return redirect("dashboard:page-detail", page_id=page.pk)

    return render(request, "dashboard/page/section_form.html", {
        "page": page, "form": form, "section": None, "title": "افزودن بخش",
    })


@staff_required(perm="pages.change_page")
@require_http_methods(["GET", "POST"])
def page_section_edit(request, page_id, section_id):
    page = get_object_or_404(Page, pk=page_id)
    section = get_object_or_404(PageSection, pk=section_id, page=page)
    form = PageSectionForm(request.POST or None, request.FILES or None, instance=section)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_activity(request, "update", obj=section, details="ویرایش بخش صفحه")
        messages.success(request, "بخش بروزرسانی شد.")
        return redirect("dashboard:page-detail", page_id=page.pk)

    return render(request, "dashboard/page/section_form.html", {
        "page": page, "form": form, "section": section,
        "title": f"ویرایش بخش: {section.title or section.get_section_type_display()}",
    })


@staff_required(perm="pages.change_page")
@require_POST
def page_section_delete(request, page_id, section_id):
    section = get_object_or_404(PageSection, pk=section_id, page_id=page_id)
    section.delete()
    log_activity(request, "delete", obj=section, details="حذف بخش صفحه")
    return redirect("dashboard:page-detail", page_id=page_id)
