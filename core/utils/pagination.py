"""صفحه‌بندی استاندارد."""
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator


def paginate(request, queryset, per_page: int = 24):
    """صفحه‌بندی امن بر اساس ?page="""
    paginator = Paginator(queryset, per_page)
    try:
        page_number = int(request.GET.get("page", 1) or 1)
    except (TypeError, ValueError):
        page_number = 1
    page_number = max(1, min(page_number, paginator.num_pages or 1))
    try:
        page_obj = paginator.page(page_number)
    except (EmptyPage, PageNotAnInteger):
        page_obj = paginator.page(1)

    page_obj.url_helper = QueryStringBuilder(request)
    return page_obj


class QueryStringBuilder:
    """ساخت لینک صفحه‌ها با حفظ فیلترهای فعال."""

    def __init__(self, request):
        self.querydict = request.GET.copy()

    def page_url(self, page_number: int) -> str:
        self.querydict["page"] = str(page_number)
        return f"?{self.querydict.urlencode()}"
