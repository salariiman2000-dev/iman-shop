"""ویوهای وبلاگ."""
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from core.utils.pagination import paginate

from .models import BlogCategory, BlogTag, Post


@require_GET
def post_list(request):
    """لیست مقالات + جستجو و دسته/برچسب."""
    # انتشار خودکار مقالات زمان‌بندی‌شده‌ای که موعدشان رسیده است
    Post.objects.filter(
        status=Post.STATUS_SCHEDULED, published_at__lte=timezone.now()
    ).update(status=Post.STATUS_PUBLISHED)

    posts = Post.objects.published().select_related("category", "author")

    category_slug = request.GET.get("category")
    if category_slug:
        posts = posts.filter(category__slug=category_slug)

    tag_slug = request.GET.get("tag")
    if tag_slug:
        posts = posts.filter(tags__slug=tag_slug)

    query = (request.GET.get("q") or "").strip()
    if query:
        posts = posts.filter(Q(title__icontains=query) | Q(excerpt__icontains=query))

    page_obj = paginate(request, posts, per_page=12)
    return render(request, "blog/list.html", {
        "posts": page_obj,
        "categories": BlogCategory.objects.all(),
        "current_category": category_slug or "",
        "current_tag": tag_slug or "",
        "query": query,
        "breadcrumbs": [{"title": "وبلاگ", "url": None}],
    })


@require_GET
def post_detail(request, slug):
    post = get_object_or_404(
        Post.objects.published().prefetch_related("tags", "related_products__images"),
        slug=slug,
    )
    Post.objects.filter(pk=post.pk).update(view_count=F("view_count") + 1)
    related_posts = (
        Post.objects.published()
        .filter(Q(category=post.category) | Q(tags__in=post.tags.all()))
        .exclude(pk=post.pk).distinct()[:4]
    )
    return render(request, "blog/detail.html", {
        "post": post,
        "related_posts": related_posts,
        "breadcrumbs": [
            {"title": "وبلاگ", "url": "/blog/"},
            {"title": post.title, "url": None},
        ],
    })


@require_GET
def category_view(request, slug):
    category = get_object_or_404(BlogCategory, slug=slug)
    posts = Post.objects.published().filter(category=category)
    page_obj = paginate(request, posts, per_page=12)
    return render(request, "blog/list.html", {
        "posts": page_obj,
        "categories": BlogCategory.objects.all(),
        "current_category": slug,
        "breadcrumbs": [
            {"title": "وبلاگ", "url": "/blog/"},
            {"title": category.name, "url": None},
        ],
    })
