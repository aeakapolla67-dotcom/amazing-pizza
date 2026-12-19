from django.urls import path, re_path
from . import views, admin_views, ai_views

urlpatterns = [
    # Home
    path("", views.home, name="home"),

    # Product
    path("products/", views.product_list, name="product_list"),
    path("products/suggest/", views.product_suggest, name="product_suggest"),
    path("products/<int:size>/", views.product_detail, name="product_detail"),
    re_path(r"^products/(?P<slug>[\w-]+)/$", views.product_detail_slug_redirect, name="product_detail_slug_redirect"),

    # Cart
    path("cart/", views.cart_detail, name="cart_detail"),
    path("cart/mini-api/", views.cart_mini_api, name="cart_mini_api"),
    path("cart/count/", views.cart_count_ajax, name="cart_count_ajax"),

    # ---------- AJAX ----------
    path("add-to-cart-ajax/<int:product_id>/", views.add_to_cart_ajax, name="add_to_cart_ajax"),
    path("cart/increase-ajax/<int:item_id>/", views.increase_item_ajax, name="increase_item_ajax"),
    path("cart/decrease-ajax/<int:item_id>/", views.decrease_item_ajax, name="decrease_item_ajax"),
    path("cart/remove-ajax/<int:item_id>/", views.remove_item_ajax, name="remove_item_ajax"),
    path("cart/toggle-box-ajax/<int:item_id>/", views.toggle_box_ajax, name="toggle_box_ajax"),
    path("cart/set-quantity-ajax/<int:item_id>/", views.set_quantity_ajax, name="set_quantity_ajax"),

    # ---------- Redirect ----------
    path("cart/decrease/<int:item_id>/", views.decrease_item, name="decrease_item"),
    path("cart/remove/<int:item_id>/", views.remove_item, name="remove_item"),

    # Checkout
    path("checkout/", views.checkout, name="checkout"),
    path("checkout/success/<int:order_id>/", views.order_success, name="order_success"),
    path("checkout/validate-coupon/", views.validate_coupon, name="validate_coupon"),

    # Geo lookup (ตำบล/อำเภอ/จังหวัดจากพิกัด GPS ด้วยข้อมูลของระบบเราเอง)
    path("api/geo/nearest-subdistrict/", views.api_nearest_subdistrict, name="api_nearest_subdistrict"),
    path("api/geo/subdistricts/", views.api_subdistricts, name="api_subdistricts"),

    # Orders
    path("my-orders/", views.my_orders, name="my_orders"),
    path("my-orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("my-orders/<int:pk>/cancel/", views.order_cancel, name="order_cancel"),
    path("my-orders/<int:pk>/notify-payment/", views.notify_payment, name="notify_payment"),
    path("my-orders/<int:pk>/invoice/", views.order_invoice, name="order_invoice"),

    # ========== ADMIN DASHBOARD ==========
    path("admin-dashboard/", admin_views.dashboard, name="admin_dashboard"),
    path("admin-dashboard/chart-data/", admin_views.chart_data_api, name="admin_chart_data"),
    path("admin-dashboard/production/", admin_views.production_summary_view, name="admin_production"),
    path("admin-dashboard/production-summary/", admin_views.production_summary_api, name="admin_production_summary"),
    path("admin-dashboard/production-plan/", admin_views.production_plan_api, name="admin_production_plan"),
    path("admin-dashboard/cost-assumptions/", admin_views.cost_assumptions, name="admin_cost_assumptions"),
    path("admin-dashboard/orders/export/", admin_views.export_orders_csv, name="admin_orders_export"),
    path("admin-dashboard/orders/", admin_views.order_list, name="admin_order_list"),
    path("admin-dashboard/orders/<int:pk>/", admin_views.order_detail, name="admin_order_detail"),
    path("admin-dashboard/orders/<int:pk>/update-status/", admin_views.order_update_status, name="admin_order_update_status"),
    path("admin-dashboard/orders/<int:pk>/delete/", admin_views.order_delete, name="admin_order_delete"),
    path("admin-dashboard/products/", admin_views.product_list, name="admin_product_list"),
    path("admin-dashboard/products/create/", admin_views.product_create, name="admin_product_create"),
    path("admin-dashboard/products/<int:pk>/edit/", admin_views.product_edit, name="admin_product_edit"),
    path("admin-dashboard/products/<int:pk>/delete/", admin_views.product_delete, name="admin_product_delete"),
    path("admin-dashboard/categories/", admin_views.category_list, name="admin_category_list"),
    path("admin-dashboard/categories/create/", admin_views.category_create, name="admin_category_create"),
    path("admin-dashboard/categories/<int:pk>/edit/", admin_views.category_edit, name="admin_category_edit"),
    path("admin-dashboard/categories/<int:pk>/delete/", admin_views.category_delete, name="admin_category_delete"),
    path("admin-dashboard/users/", admin_views.user_list, name="admin_user_list"),
    path("admin-dashboard/users/<int:pk>/", admin_views.user_detail, name="admin_user_detail"),
    path("admin-dashboard/users/<int:pk>/toggle-active/", admin_views.user_toggle_active, name="admin_user_toggle_active"),
    path("admin-dashboard/users/<int:pk>/update-role/", admin_views.user_update_role, name="admin_user_update_role"),
    path("admin-dashboard/users/<int:pk>/delete/", admin_views.user_delete, name="admin_user_delete"),

    # ========== FORECAST ==========
    path("admin-dashboard/forecast/", admin_views.forecast_dashboard, name="admin_forecast"),

    # ========== AI ==========
    path("ai/chat/", ai_views.chat_api, name="ai_chat"),
    path("admin-dashboard/ai-chat/", ai_views.admin_chat_view, name="admin_chat"),
    path("admin-dashboard/ai-chat/api/", ai_views.admin_chat_api, name="admin_chat_api"),
    path("admin-dashboard/review-analysis/", ai_views.review_analysis, name="admin_review_analysis"),
    path("admin-dashboard/reviews/<int:pk>/delete/", admin_views.review_delete, name="admin_review_delete"),
]