import json
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.db import transaction
from django.conf import settings
from django.utils import timezone

from cart.models import Cart, CartItem
from products.models import Products
from .models import Order, OrderItem, Payment


def get_cart(request):
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart


@login_required
def checkout(request):
    cart = get_cart(request)
    cart_items = CartItem.objects.filter(cart=cart).select_related("product")

    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect("cart")

    for item in cart_items:
        if not item.product.is_available or item.product.stock < item.quantity:
            messages.error(
                request,
                f"Product '{item.product.name}' is not available in the requested quantity.",
            )
            return redirect("cart")

    total = sum(item.product.price * item.quantity for item in cart_items)

    context = {
        "cart_items": cart_items,
        "total": total,
    }
    return render(request, "orders/checkout.html", context)


@login_required
@require_POST
def create_order(request):
    cart = get_cart(request)
    cart_items = CartItem.objects.filter(cart=cart).select_related("product")

    if not cart_items.exists():
        return JsonResponse({"error": "Cart is empty"}, status=400)

    for item in cart_items:
        if not item.product.is_available or item.product.stock < item.quantity:
            return JsonResponse(
                {"error": f"Product '{item.product.name}' is not available"}, status=400
            )

    full_name = request.POST.get("full_name", "").strip()
    email = request.POST.get("email", "").strip()
    phone = request.POST.get("phone", "").strip()
    address = request.POST.get("address", "").strip()
    city = request.POST.get("city", "").strip()
    state = request.POST.get("state", "").strip()
    postal_code = request.POST.get("postal_code", "").strip()

    if not all([full_name, email, phone, address, city, state, postal_code]):
        return JsonResponse({"error": "All fields are required"}, status=400)

    total_amount = sum(item.product.price * item.quantity for item in cart_items)

    try:
        with transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                full_name=full_name,
                email=email,
                phone=phone,
                address=address,
                city=city,
                state=state,
                postal_code=postal_code,
                total_amount=total_amount,
                status="Pending",
                payment_status="Pending",
            )

            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    product_name=item.product.name,
                    product_price=item.product.price,
                    quantity=item.quantity,
                )

            Payment.objects.create(
                order=order,
                amount=total_amount,
                currency="INR",
                payment_method="Mock",
                status="Created",
            )

            request.session["pending_order_id"] = order.id

            return JsonResponse(
                {
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "transaction_id": order.payment.transaction_id,
                    "amount": str(total_amount),
                    "currency": "INR",
                    "redirect_url": f"/orders/mock-payment/{order.order_number}/",
                }
            )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@login_required
def mock_payment(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        messages.error(request, "Payment record not found.")
        return redirect("checkout")

    if payment.status == "Successful":
        messages.info(request, "This payment has already been processed.")
        return redirect("payment_success", order_number=order.order_number)

    if order.payment_status == "Paid":
        return redirect("payment_success", order_number=order.order_number)

    context = {
        "order": order,
        "payment": payment,
    }
    return render(request, "orders/mock_payment.html", context)


@login_required
@require_POST
def process_payment_success(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        return JsonResponse({"error": "Payment record not found"}, status=400)

    if order.user != request.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    if payment.status == "Successful":
        return JsonResponse(
            {"status": "already_processed", "redirect_url": f"/orders/payment/success/?order_number={order.order_number}"}
        )

    if order.payment_status == "Paid":
        return JsonResponse(
            {"status": "already_paid", "redirect_url": f"/orders/payment/success/?order_number={order.order_number}"}
        )

    for item in order.items.all():
        product = item.product
        if not product.is_available or product.stock < item.quantity:
            payment.status = "Failed"
            payment.save()

            order.payment_status = "Failed"
            order.status = "Cancelled"
            order.save()

            return JsonResponse(
                {
                    "error": f"Product '{product.name}' is no longer available in the requested quantity.",
                    "redirect_url": f"/orders/payment/failed/?order_number={order.order_number}",
                },
                status=400,
            )

    try:
        with transaction.atomic():
            payment.status = "Successful"
            payment.save()

            order.payment_status = "Paid"
            order.status = "Confirmed"
            order.save()

            for item in order.items.all():
                product = item.product
                product.stock -= item.quantity
                if product.stock <= 0:
                    product.is_available = False
                product.save()

            cart = get_cart(request)
            CartItem.objects.filter(cart=cart).delete()

            if "pending_order_id" in request.session:
                del request.session["pending_order_id"]

        return JsonResponse(
            {
                "status": "success",
                "redirect_url": f"/orders/payment/success/?order_number={order.order_number}",
            }
        )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@login_required
@require_POST
def process_payment_failed(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        return JsonResponse({"error": "Payment record not found"}, status=400)

    if order.user != request.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    if payment.status in ["Successful", "Failed"]:
        return JsonResponse(
            {"status": "already_processed", "redirect_url": f"/orders/payment/failed/?order_number={order.order_number}"}
        )

    payment.status = "Failed"
    payment.save()

    order.payment_status = "Failed"
    order.status = "Cancelled"
    order.save()

    return JsonResponse(
        {
            "status": "failed",
            "redirect_url": f"/orders/payment/failed/?order_number={order.order_number}",
        }
    )


@login_required
@require_POST
def process_payment_cancel(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        return JsonResponse({"error": "Payment record not found"}, status=400)

    if order.user != request.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    if payment.status == "Successful":
        return JsonResponse(
            {"status": "already_paid", "redirect_url": f"/orders/payment/success/?order_number={order.order_number}"}
        )

    payment.status = "Failed"
    payment.save()

    order.payment_status = "Failed"
    order.status = "Cancelled"
    order.save()

    return JsonResponse(
        {
            "status": "cancelled",
            "redirect_url": f"/orders/payment/failed/?order_number={order.order_number}",
        }
    )


@login_required
def payment_success(request):
    order_number = request.GET.get("order_number")
    order = get_object_or_404(Order, order_number=order_number, user=request.user)

    context = {"order": order}
    return render(request, "orders/payment_success.html", context)


@login_required
def payment_failed(request):
    order_number = request.GET.get("order_number")
    order = get_object_or_404(Order, order_number=order_number, user=request.user)

    context = {"order": order}
    return render(request, "orders/payment_failed.html", context)


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related("items__product")
    context = {"orders": orders}
    return render(request, "orders/order_history.html", context)


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        order_number=order_number,
        user=request.user
    )
    context = {"order": order}
    return render(request, "orders/order_detail.html", context)