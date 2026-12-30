"""تست نظرات و پرسش‌ها: خرید واقعی، جلوگیری از تکرار، مودریشن."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from categories.models import Category
from products.models import Product
from reviews.models import Answer, Question, Review, ReviewHelpfulVote

User = get_user_model()


def _product():
    category, _ = Category.objects.get_or_create(name="تست نظر")
    return Product.objects.create(name="کالای نظر", price=100_000, stock=5, category=category)


class ReviewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("r@example.com", "Pass12345")
        self.product = _product()

    def test_review_starts_pending(self):
        review = Review.objects.create(
            product=self.product, user=self.user, rating=5, body="عالی بود",
        )
        self.assertEqual(review.status, Review.STATUS_PENDING)
        self.assertFalse(review.is_verified_buyer)

    def test_duplicate_review_blocked_at_model_level(self):
        Review.objects.create(product=self.product, user=self.user, rating=4, body="خوب")
        with self.assertRaises(Exception):
            Review.objects.create(product=self.product, user=self.user, rating=5, body="دوباره")

    def test_approval_updates_product_rating(self):
        Review.objects.create(
            product=self.product, user=self.user, rating=4, body="خوب",
            status=Review.STATUS_APPROVED,
        )
        other = User.objects.create_user("r2@example.com", "Pass12345")
        review2 = Review.objects.create(
            product=self.product, user=other, rating=2, body="متوسط",
            status=Review.STATUS_APPROVED,
        )
        self.product.refresh_from_db()
        self.assertEqual(self.product.rating_count, 2)
        self.assertEqual(str(self.product.rating_avg), "3.00")

        # رد یک نظر → خروج از میانگین
        review2.status = Review.STATUS_REJECTED
        review2.save()
        review2.update_product_rating()
        self.product.refresh_from_db()
        self.assertEqual(self.product.rating_count, 1)

    def test_helpful_vote_toggle(self):
        review = Review.objects.create(
            product=self.product, user=self.user, rating=5, body="",
            status=Review.STATUS_APPROVED,
        )
        ReviewHelpfulVote.objects.create(review=review, user=self.user)
        self.assertEqual(review.helpful_count, 0)  # شمارنده با API بروزرسانی می‌شود


class QuestionTests(TestCase):
    def test_question_and_official_answer(self):
        user = User.objects.create_user("q@example.com", "Pass12345")
        product = _product()
        question = Question.objects.create(product=product, user=user, body="رنگش چیست؟")
        staff = User.objects.create_user(
            "staff@example.com", "Pass12345", is_staff=True, email_verified=True,
        )
        answer = Answer.objects.create(
            question=question, user=staff, body="رنگ آبی", is_official=True,
        )
        self.assertTrue(answer.is_official)
        self.assertEqual(question.answers.count(), 1)


class ProductDetailRenderingTests(TestCase):
    """رندر صفحه کالا برای کاربر وارد‌شده — رگرسیون باگ NoReverseMatch اسلاگ فارسی."""

    def test_detail_page_renders_for_logged_in_user_with_persian_slug(self):
        from accounts.models import User
        from categories.models import Category

        user = User.objects.create_user("viewer@test.local", "Pass12345",
                                       email_verified=True)
        category = Category.objects.create(name="دسته تست")
        product = Product.objects.create(
            name="گوشی هوشمند تست", price=10_000_000, stock=2, category=category,
        )
        # اسلاگ فارسی (slugify_persian در save اعمال می‌شود)
        self.client.force_login(user)
        response = self.client.get(product.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        # لینک فرم ثبت نظر باید بدون خطا (اسلاگ انکدشده) رندر شود
        from urllib.parse import quote

        self.assertContains(response, f"/review/product/{quote(product.slug)}/")
        # فرم پرسش هم
        self.assertContains(response, f"/review/question/{quote(product.slug)}/")
