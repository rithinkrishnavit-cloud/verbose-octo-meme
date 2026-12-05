from django.urls import path
from . import views

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("create/", views.create_order, name="create_order"),
    path("payment/verify/", views.verify_payment, name="verify_payment"),
    path("payment/success/", views.payment_success, name="payment_success"),
    path("payment/failed/", views.payment_failed, name="payment_failed"),
    path("history/", views.order_history, name="order_history"),
    path("<str:order_number>/", views.order_detail, name="order_detail"),
    path("webhook/", views.razorpay_webhook, name="razorpay_webhook"),
]