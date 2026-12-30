"""ویوهای نظرات و پرسش‌ها."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from core.ratelimit import rate_limit
from notifications.services import send_email
from products.models import Product

from .forms import AnswerForm, QuestionForm, ReviewForm, validate_attachments
from .models import Answer, Question, Review, ReviewHelpfulVote, ReviewReport

User = get_user_model()


def _verified_email_required(request):
    if not request.user.email_verified:
        messages.info(request, "برای ثبت نظر، ابتدا ایمیل خود را تأیید کنید.")
        return False
    return True


@rate_limit("review", limit=5, seconds=3600)
@require_POST
def create_review(request, slug):
    if not request.user.is_authenticated:
        messages.info(request, "برای ثبت نظر وارد شوید.")
        return redirect("accounts:login")
    if not _verified_email_required(request):
        return redirect(request.META.get("HTTP_REFERER") or "/")

    product = get_object_or_404(Product, slug=slug, is_active=True)
    form = ReviewForm(request.POST)

    image_errors = validate_attachments(request.FILES.getlist("images"), "image")
    video_errors = validate_attachments(request.FILES.getlist("videos"), "video")
    errors = image_errors + video_errors

    if form.is_valid() and not errors:
        if Review.objects.filter(user=request.user, product=product).exists():
            messages.error(request, "شما قبلاً برای این محصول نظر ثبت کرده‌اید.")
            return redirect(product.get_absolute_url())

        # نشان خرید واقعی: آیا کاربر این محصول را خریده است؟
        order_item = (
            request.user.orders.filter(
                status__in=["paid", "processing", "shipped", "delivered"],
                items__product=product,
            )
            .order_by("-created_at")
            .first()
        )
        verified_buyer = order_item is not None
        linked_item = (
            order_item.items.filter(product=product).first() if order_item else None
        )

        review = Review.objects.create(
            product=product,
            user=request.user,
            order_item=linked_item,
            rating=form.cleaned_data["rating"],
            title=form.cleaned_data["title"],
            body=form.cleaned_data["body"],
            is_verified_buyer=verified_buyer,
            status=Review.STATUS_PENDING,
        )
        for file in request.FILES.getlist("images")[:5]:
            review.attachments.create(file=file, kind="image")
        for file in request.FILES.getlist("videos")[:2]:
            review.attachments.create(file=file, kind="video")

        messages.success(
            request, "نظر شما ثبت شد و پس از بررسی کارشناسان منتشر می‌شود."
        )
        return redirect(product.get_absolute_url())

    for err in errors:
        messages.error(request, err)
    for err in form.non_field_errors() + sum(form.errors.values(), []):
        messages.error(request, err)
    return redirect(product.get_absolute_url())


@require_POST
def review_helpful(request, pk):
    """رأی مفید بودن نظر (هر کاربر یک‌بار)."""
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login"}, status=401)

    review = get_object_or_404(Review, pk=pk, status=Review.STATUS_APPROVED)
    vote, created = ReviewHelpfulVote.objects.get_or_create(
        review=review, user=request.user
    )
    if not created:
        vote.delete()
        review.helpful_count = max(0, review.helpful_count - 1)
        added = False
    else:
        review.helpful_count += 1
        added = True
    review.save(update_fields=["helpful_count"])
    return JsonResponse({"ok": True, "added": added, "count": review.helpful_count})


@require_POST
def review_report(request, pk):
    """گزارش نظر نامناسب."""
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login"}, status=401)

    review = get_object_or_404(Review, pk=pk)
    reason = request.POST.get("reason", "")[:200]
    _, created = ReviewReport.objects.get_or_create(
        review=review, user=request.user, defaults={"reason": reason}
    )
    if created:
        Review.objects.filter(pk=review.pk).update(
            report_count=review.report_count + 1
        )
    return JsonResponse({"ok": True, "reported": True})


@rate_limit("question", limit=10, seconds=3600)
@require_POST
def create_question(request, slug):
    if not request.user.is_authenticated:
        messages.info(request, "برای پرسش، وارد شوید.")
        return redirect("accounts:login")
    if not _verified_email_required(request):
        return redirect(request.META.get("HTTP_REFERER") or "/")

    product = get_object_or_404(Product, slug=slug, is_active=True)
    form = QuestionForm(request.POST)
    if form.is_valid():
        Question.objects.create(product=product, user=request.user,
                                body=form.cleaned_data["body"])
        messages.success(request, "پرسش شما ثبت شد و به‌زودی پاسخ داده می‌شود.")
    else:
        for err in sum(form.errors.values(), []):
            messages.error(request, err)
    return redirect(f"{product.get_absolute_url()}#questions")


@require_POST
def create_answer(request, pk):
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login"}, status=401)

    question = get_object_or_404(Question, pk=pk, status=Question.STATUS_APPROVED)
    form = AnswerForm(request.POST)
    if form.is_valid():
        answer = Answer.objects.create(
            question=question, user=request.user, body=form.cleaned_data["body"],
            is_official=request.user.is_staff,
        )
        # اطلاع ایمیلی به پرسشگر
        send_email(
            to=question.user.email,
            template="question_answered",
            subject="پاسخ جدید برای پرسش شما",
            context={"user": question.user, "question": question, "answer": answer},
        )
        return JsonResponse({
            "ok": True,
            "body": answer.body,
            "author": answer.user.full_name,
            "official": answer.is_official,
            "created": answer.created_at.strftime("%Y/%m/%d %H:%M"),
        })
    return JsonResponse({"ok": False, "error": "فرم نامعتبر است."}, status=400)
