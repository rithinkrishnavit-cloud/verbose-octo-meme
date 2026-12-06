from django.urls import path
from . import views

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("create/", views.create_order, name="create_order"),
    path("mock-payment/<str:order_number>/", views.mock_payment, name="mock_payment"),
    path(
        "payment/success/process/<str:order_number>/",
        views.process_payment_success,
        name="process_payment_success",
    ),
    path(
        "payment/process/<str:action>/<str:order_number>/",
        views.process_payment,
        name="process_payment",
    ),
    path(
        "payment/failed/process/<str:order_number>/",
        views.process_payment,
        {"action": "failed"},
        name="process_payment_failed",
    ),
    path(
        "payment/cancel/process/<str:order_number>/",
        views.process_payment,
        {"action": "cancel"},
        name="process_payment_cancel",
    ),
    path("payment/success/", views.payment_success, name="payment_success"),
    path("payment/failed/", views.payment_failed, name="payment_failed"),
    path("history/", views.order_history, name="order_history"),
    path("<str:order_number>/", views.order_detail, name="order_detail"),
]
