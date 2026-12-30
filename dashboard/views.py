"""پنل مدیریت: صفحه اصلی، گزارش‌ها، تنظیمات و نقش‌ها."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import AccountDeletionRequest
from core.models import SiteSetting
from reports.services import (
    bestsellers,
    low_stock_products,
    orders_report,
    payment_status_report,
    profit_report,
    revenue_summary,
    sales_chart_data,
)

from .audit import log_activity as audit_log
from .forms import admin_form
from .permissions import staff_required

User = get_user_model()


@staff_required
@require_GET
def home(request):
    """داشبورد اصلی — آمار واقعی از دیتابیس."""
    summary = revenue_summary()
    return render(request, "dashboard/home.html", {
        "summary": summary,
        "users_count": User.objects.filter(is_staff=False).count(),
        "bestsellers": bestsellers(8),
        "low_stock": low_stock_products(8),
        "pending_deletions": AccountDeletionRequest.objects.filter(
            status=AccountDeletionRequest.STATUS_PENDING
        ).count(),
    })


@staff_required
@require_GET
def charts_data(request):
    """داده نمودار فروش (JSON) برای صفحه اصلی پنل."""
    from django.http import JsonResponse

    days = 30
    try:
        days = max(7, min(90, int(request.GET.get("days", 30))))
    except ValueError:
        days = 30
    series = sales_chart_data(days)
    return JsonResponse({
        "labels": [point["date"] for point in series],
        "revenue": [point["revenue"] for point in series],
        "count": [point["count"] for point in series],
    })


@staff_required(perm="reports.view_expense")
@require_GET
def reports(request):
    """گزارش‌های مالی: درآمد، سود، وضعیت پرداخت و سفارش‌ها."""
    try:
        days = max(7, min(365, int(request.GET.get("days", 30))))
    except ValueError:
        days = 30

    profit = profit_report(days)
    export_format = request.GET.get("export")
    if export_format:
        from .exports import build_export_response

        rows = [[
            "درآمد", profit["revenue"],
        ], ["بهای تمام‌شده کالا", profit["cogs"]],
            ["هزینه‌های ثبت‌شده", profit["expenses"]], ["سود خالص", profit["profit"]]]
        audit_log(request, "export", model_name="FinanceReport",
                  details=f"خروجی مالی {export_format}")
        return build_export_response(
            export_format, rows, ["شرح", "مبلغ (تومان)"], "iman-finance", "گزارش مالی"
        )

    return render(request, "dashboard/reports.html", {
        "profit": profit,
        "summary": revenue_summary(),
        "payment_report": payment_status_report(),
        "orders_report": orders_report(),
        "bestsellers": bestsellers(10),
        "low_stock": low_stock_products(10),
        "days": days,
    })


@staff_required
@require_GET
def finance_chart(request):
    """سری زمانی درآمد برای نمودار گزارش‌ها."""
    from django.http import JsonResponse

    try:
        days = max(7, min(365, int(request.GET.get("days", 30))))
    except ValueError:
        days = 30
    series = sales_chart_data(days)
    return JsonResponse({
        "labels": [point["date"] for point in series],
        "revenue": [point["revenue"] for point in series],
        "count": [point["count"] for point in series],
    })


# ----------------------------------------------------------------------------
# تنظیمات فروشگاه
# ----------------------------------------------------------------------------
@staff_required
@require_http_methods(["GET", "POST"])
def settings(request):
    """ویرایش تنظیمات یکتای فروشگاه."""
    instance = SiteSetting.get_settings()
    form_class = admin_form(SiteSetting, exclude=["updated_at"])

    if request.method == "POST":
        form = form_class(request.POST, request.FILES, instance=instance)
        if form.is_valid():
            form.save()
            audit_log(request, "update", obj=instance, details="تغییر تنظیمات فروشگاه")
            messages.success(request, "تنظیمات ذخیره شد.")
            return redirect("dashboard:settings")
    else:
        form = form_class(instance=instance)

    return render(request, "dashboard/generic/form.html", {
        "config": type("C", (), {"key": "settings", "title": "تنظیمات",
                                 "singular": "تنظیمات"})(),
        "form": form,
        "title": "تنظیمات فروشگاه",
        "obj": instance,
    })


# ----------------------------------------------------------------------------
# نقش‌ها و دسترسی‌ها (RBAC)
# ----------------------------------------------------------------------------
@staff_required
@require_GET
def roles(request):
    from django.contrib.contenttypes.models import ContentType

    from .registry import ENTITIES

    groups = Group.objects.all().order_by("name")
    seen, models = set(), []
    for config in ENTITIES.values():
        model = config.get_model()
        if model not in seen:
            seen.add(model)
            models.append(model)
    local_ctypes = ContentType.objects.get_for_models(*models).values()
    permissions = (
        Permission.objects.filter(content_type__in=local_ctypes)
        .select_related("content_type")
        .order_by("content_type__app_label", "codename")
    )
    return render(request, "dashboard/roles.html", {
        "groups": groups,
        "permissions": permissions,
    })


@staff_required
@require_http_methods(["GET", "POST"])
def role_edit(request, group_id=None):
    """ایجاد/ویرایش نقش با انتخاب مجوزها."""
    group = get_object_or_404(Group, pk=group_id) if group_id else None
    from django.contrib.contenttypes.models import ContentType

    from .registry import ENTITIES

    allowed_ctypes = list(
        ContentType.objects.get_for_models(
            *[config.get_model() for config in ENTITIES.values()]
        ).values()
    )

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if not name:
            messages.error(request, "نام نقش الزامی است.")
            return redirect(request.path)
        group = group or Group(name=name)
        group.name = name
        group.save()
        group.permissions.set(
            Permission.objects.filter(pk__in=request.POST.getlist("perms"))
        )
        audit_log(request, "update", obj=group,
                  details=f"ذخیره نقش {name} با {len(request.POST.getlist('perms'))} مجوز")
        messages.success(request, f"نقش «{name}» ذخیره شد.")
        return redirect("dashboard:roles")

    perms_by_model: dict[str, list] = {}
    for perm in (
        Permission.objects.filter(content_type__in=allowed_ctypes)
        .select_related("content_type").order_by("content_type__model", "codename")
    ):
        key = f"{perm.content_type.app_label}.{perm.content_type.model}"
        perms_by_model.setdefault(key, []).append(perm)

    return render(request, "dashboard/role_form.html", {
        "group": group,
        "group_perms": set(group.permissions.values_list("pk", flat=True)) if group else set(),
        "perms_by_model": perms_by_model,
    })


@staff_required
@require_POST
def role_delete(request, group_id):
    group = get_object_or_404(Group, pk=group_id)
    if group.user_set.exists():
        messages.error(request, "ابتدا کاربران این نقش را تغییر دهید.")
        return redirect("dashboard:roles")
    audit_log(request, "delete", obj=group, details="حذف نقش")
    group.delete()
    messages.success(request, "نقش حذف شد.")
    return redirect("dashboard:roles")


# ----------------------------------------------------------------------------
# درخواست‌های حذف حساب
# ----------------------------------------------------------------------------
@staff_required
@require_GET
def deletion_requests(request):
    items = AccountDeletionRequest.objects.select_related("user") \
        .order_by("status", "-requested_at")
    return render(request, "dashboard/deletion_requests.html", {"items": items})


@staff_required
@require_POST
def deletion_process(request, request_id):
    from accounts.services import anonymize_user
    from django.utils import timezone

    item = get_object_or_404(AccountDeletionRequest, pk=request_id)
    action = request.POST.get("action")
    if action == "process" and item.status == item.STATUS_PENDING:
        anonymize_user(item.user)
        item.status = item.STATUS_PROCESSED
        item.processed_at = timezone.now()
        item.save(update_fields=["status", "processed_at"])
        audit_log(request, "security", obj=item, details="حذف اطلاعات حساب مشتری")
        messages.success(request, "اطلاعات حساب مشتری حذف و حساب بی‌نام شد.")
    elif action == "reject":
        item.status = item.STATUS_REJECTED
        item.processed_at = timezone.now()
        item.save(update_fields=["status", "processed_at"])
        messages.info(request, "درخواست رد شد.")
    return redirect("dashboard:deletion-requests")
