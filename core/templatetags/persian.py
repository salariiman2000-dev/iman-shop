"""فیلترها و تگ‌های قالب فارسی: ارقام فارسی، قیمت، تاریخ شمسی."""
from django import template

from core.utils.jalali import format_jalali
from core.utils.text import format_price, to_persian_digits

register = template.Library()


@register.filter(name="fa")
def persian_digits(value) -> str:
    """تبدیل ارقام انگلیسی به فارسی: {{ 1405|fa }} ← ۱۴۰۵"""
    return to_persian_digits(str(value))


@register.filter(name="price")
def price(value) -> str:
    """مبلغ با جداکننده هزارگان فارسی: {{ 1250000|price }} ← ۱٬۲۵۰٬۰۰۰"""
    return to_persian_digits(format_price(value))


@register.filter(name="price_toman")
def price_toman(value) -> str:
    """مبلغ + واحد تومان."""
    return f"{to_persian_digits(format_price(value))} تومان"


@register.filter(name="jdate")
def jdate(value) -> str:
    """تاریخ شمسی خوانا."""
    return to_persian_digits(format_jalali(value))


@register.filter(name="jdatetime")
def jdatetime(value) -> str:
    """تاریخ شمسی + ساعت."""
    return to_persian_digits(format_jalali(value, with_time=True))


@register.filter(name="percent_fa")
def percent_fa(value) -> str:
    """درصد فارسی."""
    return f"{to_persian_digits(str(value))}٪"


@register.filter(name="abs_value")
def abs_value(value) -> int:
    """قدر مطلق عدد."""
    try:
        return abs(int(value))
    except (TypeError, ValueError):
        return 0


@register.filter(name="get_item")
def get_item(dictionary, key):
    """دسترسی امن به عضو دیکشنری: {{ mydict|get_item:key }}"""
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None


@register.filter(name="jsonify")
def jsonify(value) -> str:
    """خروجی امن JSON برای جاوااسکریپت."""
    import json

    return json.dumps(str(value), ensure_ascii=False)


@register.simple_tag(takes_context=True)
def active_nav(context, *url_names) -> str:
    """برجسته‌کردن منوی فعال: {% active_nav 'home' 'pages:home' %}"""
    match = context.get("request")
    if not match:
        return ""
    current = getattr(match.resolver_match, "url_name", "")
    namespace = getattr(match.resolver_match, "namespace", "")
    for name in url_names:
        if current == name or (namespace and f"{namespace}:{current}" == name):
            return "active"
    return ""


@register.simple_tag(takes_context=True)
def page_url(context, page_number: int) -> str:
    """لینک صفحه‌بندی با حفظ فیلترهای فعال: {% page_url 3 %}"""
    request = context.get("request")
    params = request.GET.copy() if request else {}
    params["page"] = page_number
    return f"?{params.urlencode()}"
