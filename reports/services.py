"""گزارش‌های مالی — همه محاسبات از داده واقعی دیتابیس."""
from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from orders.models import Order, OrderItem
from payments.models import Payment

from .models import Expense

PAID_STATUSES = Order.PAID_STATUSES


def _paid_orders(qs):
    return qs.filter(status__in=PAID_STATUSES)


def revenue_summary() -> dict:
    """فروش امروز/هفته/ماه + تعداد سفارش‌ها (بر اساس دیتابیس واقعی)."""
    now = timezone.localtime()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=today_start.weekday())  # شنبه‌محور نیست؛ تقریب هفته‌ای
    month_start = today_start.replace(day=1)

    def _stats(qs):
        agg = _paid_orders(qs).aggregate(
            revenue=Coalesce(Sum("total"), 0),
            count=Count("id"),
        )
        return {"revenue": int(agg["revenue"]), "count": int(agg["count"])}

    all_paid = _paid_orders(Order.objects.all())
    return {
        "today": _stats(Order.objects.filter(paid_at__gte=today_start)),
        "week": _stats(Order.objects.filter(paid_at__gte=week_start)),
        "month": _stats(Order.objects.filter(paid_at__gte=month_start)),
        "all_time": _stats(Order.objects.all()),
        "pending_count": Order.objects.filter(status=Order.STATUS_PENDING_PAYMENT).count(),
        "processing_count": Order.objects.filter(status=Order.STATUS_PROCESSING).count(),
    }


def sales_chart_data(days: int = 30) -> list[dict]:
    """سری زمانی فروش روزانه برای نمودار."""
    now = timezone.localtime()
    start = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)

    orders = (
        _paid_orders(Order.objects.filter(paid_at__gte=start))
        .extra(select={"day": "DATE(paid_at)"})
        .values("day")
        .annotate(revenue=Sum("total"), count=Count("id"))
        .order_by("day")
    )
    by_day = {row["day"].isoformat(): row for row in orders}

    series = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).date()
        row = by_day.get(day.isoformat(), {})
        series.append({
            "date": day.isoformat(),
            "revenue": int(row.get("revenue", 0)),
            "count": int(row.get("count", 0)),
        })
    return series


def profit_report(days: int = 30) -> dict:
    """گزارش سود: درآمد − بهای تمام‌شده کالا − هزینه‌های ثبت‌شده."""
    now = timezone.localtime()
    start = (now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)

    orders = _paid_orders(Order.objects.filter(paid_at__gte=start))
    revenue = int(orders.aggregate(total=Coalesce(Sum("total"), 0))["total"])
    cogs = _cogs_from_items(orders)
    expenses = int(
        Expense.objects.filter(date__gte=start.date())
        .aggregate(total=Coalesce(Sum("amount"), 0))["total"]
    )

    return {
        "days": days,
        "revenue": revenue,
        "cogs": cogs,
        "expenses": expenses,
        "profit": revenue - cogs - expenses,
        "orders_count": orders.count(),
    }


def _cogs_from_items(orders) -> int:
    """بهای تمام‌شده اقلام فروش‌رفته (بر اساس cost_price لحظه محاسبه)."""
    total = 0
    items = (
        OrderItem.objects.filter(order__in=orders)
        .select_related("product")
    )
    for item in items:
        if item.product_id:
            total += (item.product.cost_price or 0) * item.quantity
    return total


def payment_status_report() -> dict:
    """گزارش وضعیت پرداخت‌ها."""
    qs = Payment.objects.all()
    return {
        "success": qs.filter(status=Payment.STATUS_SUCCESS).count(),
        "pending": qs.filter(status=Payment.STATUS_PENDING).count(),
        "failed": qs.filter(status=Payment.STATUS_FAILED).count(),
        "canceled": qs.filter(status=Payment.STATUS_CANCELED).count(),
        "total_success_amount": int(
            qs.filter(status=Payment.STATUS_SUCCESS)
            .aggregate(total=Coalesce(Sum("amount"), 0))["total"]
        ),
    }


def orders_report() -> dict:
    """گزارش سفارش‌های پرداخت‌شده/نشده."""
    qs = Order.objects.all()
    result = {}
    for status, label in Order.STATUS_CHOICES:
        result[status] = {"label": label, "count": qs.filter(status=status).count()}
    return result


def bestsellers(limit: int = 10) -> list:
    """پرفروش‌ترین محصولات از داده واقعی فروش."""
    return list(
        OrderItem.objects.filter(order__status__in=PAID_STATUSES)
        .values("name", "product__slug")
        .annotate(qty=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-qty")[:limit]
    )


def low_stock_products(threshold: int = 5) -> list:
    """محصولات کم‌موجودی."""
    from products.models import Product

    result = []
    for product in Product.objects.active().order_by("stock"):
        total = product.total_stock
        if total is not None and total <= threshold:
            result.append({"name": product.name, "stock": total,
                           "url": product.get_absolute_url()})
        if len(result) >= 20:
            break
    return result
