"""URLهای پنل مدیریت اختصاصی (‎/manage/‎)."""
from django.urls import path

from . import views, views_catalog, views_sales
from . import views_generic

app_name = "dashboard"

urlpatterns = [
    # --- صفحه اصلی و گزارش‌ها
    path("", views.home, name="home"),
    path("charts/", views.charts_data, name="charts"),
    path("reports/", views.reports, name="reports"),
    path("reports/chart/", views.finance_chart, name="finance-chart"),
    path("settings/", views.settings, name="settings"),

    # --- نقش‌ها و دسترسی‌ها
    path("roles/", views.roles, name="roles"),
    path("roles/add/", views.role_edit, name="role-add"),
    path("roles/<int:group_id>/", views.role_edit, name="role-edit"),
    path("roles/<int:group_id>/delete/", views.role_delete, name="role-delete"),

    # --- درخواست‌های حذف حساب
    path("deletion-requests/", views.deletion_requests, name="deletion-requests"),
    path("deletion-requests/<int:request_id>/", views.deletion_process,
         name="deletion-process"),

    # --- چت اپراتور
    path("chat/", views_sales.chat_console, name="chat-console"),

    # --- سفارش‌ها و پرداخت
    path("orders/<int:order_id>/", views_sales.order_detail, name="order-detail"),
    path("orders/<int:order_id>/status/", views_sales.order_change_status,
         name="order-status"),
    path("orders/<int:order_id>/refund/", views_sales.order_refund, name="order-refund"),
    path("refunds/<int:refund_id>/", views_sales.refund_set_processed,
         name="refund-status"),

    # --- تیکت‌ها
    path("tickets/<int:ticket_id>/", views_sales.ticket_detail, name="ticket-detail"),
    path("tickets/<int:ticket_id>/update/", views_sales.ticket_update, name="ticket-update"),

    # --- نظرات و پرسش‌ها
    path("reviews/<int:review_id>/", views_sales.review_detail, name="review-detail"),
    path("questions/<int:question_id>/", views_sales.question_detail, name="question-detail"),

    # --- کاربران
    path("users/<int:user_id>/", views_sales.user_detail, name="user-detail"),
    path("users/<int:user_id>/wallet/", views_sales.user_wallet, name="user-wallet"),
    path("users/<int:user_id>/verify-email/", views_sales.user_verify_email, name="user-verify"),

    # --- محصولات (صفحات اختصاصی)
    path("products/add/", views_generic.entity_add, {"key": "products"}, name="product-add"),
    path("products/<int:pk>/edit/", views_generic.entity_edit, {"key": "products"}, name="product-edit"),
    path("products/<int:pk>/images/", views_catalog.product_images, name="product-images"),
    path("products/<int:pk>/images/<int:image_id>/delete/",
         views_catalog.product_image_delete, name="product-image-delete"),
    path("products/<int:pk>/images/<int:image_id>/primary/",
         views_catalog.product_image_primary, name="product-image-primary"),
    path("products/<int:pk>/variants/", views_catalog.product_variants, name="product-variants"),
    path("products/<int:pk>/variants/add/", views_catalog.product_variant_add,
         name="product-variant-add"),
    path("products/<int:pk>/variants/<int:variant_id>/",
         views_catalog.product_variant_edit, name="product-variant-edit"),
    path("products/<int:pk>/variants/<int:variant_id>/delete/",
         views_catalog.product_variant_delete, name="product-variant-delete"),
    path("products/<int:pk>/specs/", views_catalog.product_specs, name="product-specs"),
    path("products/<int:pk>/relations/", views_catalog.product_relations,
         name="product-relations"),
    path("products/<int:pk>/stock/", views_catalog.product_stock, name="product-stock"),

    # --- صفحه‌ساز
    path("pages/<int:page_id>/", views_catalog.page_detail, name="page-detail"),
    path("pages/<int:page_id>/sections/add/", views_catalog.page_section_add,
         name="page-section-add"),
    path("pages/<int:page_id>/sections/<int:section_id>/",
         views_catalog.page_section_edit, name="page-section-edit"),
    path("pages/<int:page_id>/sections/<int:section_id>/delete/",
         views_catalog.page_section_delete, name="page-section-delete"),

    # --- CRUD عمومی (همیشه آخر — الگوهای اختصاصی اولویت دارند)
    path("<str:key>/", views_generic.entity_list, name="entity-list"),
    path("<str:key>/add/", views_generic.entity_add, name="entity-add"),
    path("<str:key>/<int:pk>/", views_generic.entity_edit, name="entity-edit"),
    path("<str:key>/<int:pk>/delete/", views_generic.entity_delete, name="entity-delete"),
]
