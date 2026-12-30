"""ویوهای عمومی CRUD پنل مدیریت (بر پایه رجیستری)."""
from django.apps import apps
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from core.utils.jalali import format_jalali
from core.utils.text import to_persian_digits

from .audit import log_activity
from .forms import admin_form
from .permissions import staff_required
from .registry import ENTITIES, EntityConfig

User = get_user_model()


def get_entity(key: str) -> EntityConfig:
    config = ENTITIES.get(key)
    if config is None:
        raise Http404("موجودیت یافت نشد.")
    return config


def get_model(config: EntityConfig):
    return config.get_model()


def cell_value(obj, name: str):
    """استخراج مقدار سلول جدول لیست با انواع مختلف نام ستون."""
    # تاریخ‌های شمسی
    if name.startswith("j"):
        for source in ("created_at", "published_at", "date", "paid_at", "updated_at"):
            if name == f"j{source.replace('_at', '')}" or name == f"j{source}":
                value = getattr(obj, source, None)
                if value:
                    return to_persian_digits(format_jalali(value))
                return "—"
    # برچسب‌های ChoiceField
    if name.endswith("_label"):
        display = getattr(obj, f"get_{name[:-6]}_display", None)
        if display:
            return display()
    # متد بدون آرگومان
    attr = getattr(obj, name, None)
    if callable(attr) and name != "get_absolute_url":
        try:
            return attr()
        except Exception:
            return "—"
    if hasattr(obj, "get_absolute_url") and hasattr(attr, "get_absolute_url"):
        return attr
    if hasattr(attr, "all") and not isinstance(attr, str):  # M2M
        try:
            return "، ".join(str(item) for item in attr.all()[:3])
        except Exception:
            return "—"
    if isinstance(attr, bool):
        return "✓" if attr else "✗"
    return attr if attr not in ("", None) else "—"


def _check_perm(request, config: EntityConfig, action: str):
    perm = config.get_perm(action)
    if perm and not request.user.has_perm(perm):
        raise PermissionDenied("برای این عملیات مجوز کافی ندارید.")


# ----------------------------------------------------------------------------
# لیست
# ----------------------------------------------------------------------------
def entity_list(request, key):
    config = get_entity(key)
    _check_perm(request, config, "view")
    model = get_model(config)

    qs = model.objects.all().order_by(config.default_order)

    query = (request.GET.get("q") or "").strip()
    if query and config.search_fields:
        from django.db.models import Q

        condition = Q()
        for field_name in config.search_fields:
            condition |= Q(**{f"{field_name}__icontains": query})
        qs = qs.filter(condition)

    filter_data = {}
    for field_name in config.filter_fields:
        value = request.GET.get(field_name, "")
        if value:
            qs = qs.filter(**{field_name: value})
        filter_data[field_name] = {
            "current": value,
            "choices": _filter_choices(model, field_name),
        }

    # خروجی CSV/Excel/PDF
    export_format = request.GET.get("export")
    if export_format and config.exportable:
        rows = [
            [cell_value(obj, name) for name, _label in config.columns] for obj in qs[:2000]
        ]
        from .exports import build_export_response

        log_activity(request, "export", model_name=model.__name__,
                     details=f"خروجی {export_format} از {len(rows)} رکورد")
        return build_export_response(
            export_format, rows, [label for _n, label in config.columns],
            f"iman-{key}", title=config.title,
        )

    # بهینه‌سازی N+1: فقط فیلدهای رابطه‌ای موجود در ستون‌ها
    select_related = {
        name.split("__")[0]
        for name in config.search_fields
        if "__" in name and not name.startswith("user__is")
    }
    for name, _label in config.columns:
        try:
            field = model._meta.get_field(name)
        except Exception:
            continue
        if field.is_relation:
            select_related.add(name)
    if select_related:
        qs = qs.select_related(*select_related)
        for name, _label in config.columns:
            if name == "products_count":
                from django.db.models import Count

                qs = qs.annotate(products_count=Count("products", distinct=True))

    from core.utils.pagination import paginate

    page_obj = paginate(request, qs, per_page=25)
    items = [
        {"obj": obj,
         "cells": [cell_value(obj, name) for name, _label in config.columns]}
        for obj in page_obj.object_list
    ]

    return render(request, "dashboard/generic/list.html", {
        "config": config,
        "page_obj": page_obj,
        "items": items,
        "query": query,
        "filter_data": filter_data,
        "columns": config.columns,
    })


def _filter_choices(model, field_name: str):
    try:
        field = model._meta.get_field(field_name)
    except Exception:
        return []
    if getattr(field, "choices", None):
        return list(field.choices)
    if field.is_relation and field.related_model is not None:
        return [
            (obj.pk, str(obj)) for obj in field.related_model.objects.all()[:200]
        ]
    return []


# ----------------------------------------------------------------------------
# افزودن / ویرایش / حذف
# ----------------------------------------------------------------------------
@require_http_methods(["GET", "POST"])
def entity_add(request, key):
    config = get_entity(key)
    if config.read_only or not config.addable:
        raise Http404()
    _check_perm(request, config, "add")
    model = get_model(config)

    form_class = config.get_form_class() or admin_form(
        model, fields=config.form_fields, exclude=config.form_exclude
    )
    form = form_class(request.POST or None, request.FILES or None)

    if request.method == "POST" and form.is_valid():
        obj = form.save()
        log_activity(request, "create", model_name=model.__name__, obj=obj,
                     details=f"ایجاد {config.singular}")
        messages.success(request, f"{config.singular} با موفقیت ایجاد شد.")
        return _after_save_redirect(request, config, obj)

    return render(request, "dashboard/generic/form.html", {
        "config": config,
        "form": form,
        "title": f"افزودن {config.singular}",
        "obj": None,
    })


@require_http_methods(["GET", "POST"])
def entity_edit(request, key, pk):
    config = get_entity(key)
    if config.read_only:
        raise Http404()
    _check_perm(request, config, "change")
    model = get_model(config)
    obj = get_object_or_404(model, pk=pk)

    form_class = config.get_form_class() or admin_form(
        model, fields=config.form_fields, exclude=config.form_exclude
    )
    form = form_class(request.POST or None, request.FILES or None, instance=obj)

    if request.method == "POST" and form.is_valid():
        obj = form.save()
        log_activity(request, "update", model_name=model.__name__, obj=obj,
                     details=f"بروزرسانی {config.singular}")
        messages.success(request, f"{config.singular} بروزرسانی شد.")
        return _after_save_redirect(request, config, obj)

    return render(request, "dashboard/generic/form.html", {
        "config": config,
        "form": form,
        "title": f"ویرایش {config.singular}: {obj}",
        "obj": obj,
    })


@require_http_methods(["GET", "POST"])
def entity_delete(request, key, pk):
    config = get_entity(key)
    if config.read_only:
        raise Http404()
    _check_perm(request, config, "delete")
    model = get_model(config)
    obj = get_object_or_404(model, pk=pk)

    if request.method == "POST":
        try:
            log_activity(request, "delete", model_name=model.__name__, obj=obj,
                         details=f"حذف {config.singular}")
            obj.delete()
            messages.success(request, f"{config.singular} حذف شد.")
        except Exception as err:  # محافظت FK (مثلاً محصول دارای سفارش)
            messages.error(
                request,
                f"حذف ممکن نیست: {err} — به‌جای حذف، گزینه غیرفعال‌کردن را بررسی کنید.",
            )
        return redirect("dashboard:entity-list", key=key)

    return render(request, "dashboard/generic/delete.html", {
        "config": config, "obj": obj,
        "title": f"حذف {config.singular}",
    })


def _after_save_redirect(request, config, obj):
    if request.POST.get("_continue"):
        if config.edit_url:
            from django.urls import reverse

            return redirect(reverse(config.edit_url, args=[obj.pk]))
        return redirect("dashboard:entity-edit", key=config.key, pk=obj.pk)
    return redirect("dashboard:entity-list", key=config.key)
