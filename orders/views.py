import json
import hmac
import hashlib
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.db import transaction
from django.conf import settings
from django.utils import timezone

from cart.models import Cart, CartItem
from products.models import Products
from .models import Order, OrderItem, Payment

try:
    import razorpay
except ImportError:
    razorpay = None


def get_razorpay_client():
    if razorpay is None:
        return None
    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )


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
        "razorpay_key_id": settings.RAZORPAY_KEY_ID,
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

            client = get_razorpay_client()
            if client is None:
                raise Exception("Razorpay SDK not installed")

            razorpay_order = client.order.create(
                {
                    "amount": int(total_amount * 100),
                    "currency": "INR",
                    "payment_capture": "1",
                    "notes": {"order_number": order.order_number},
                }
            )

            Payment.objects.create(
                order=order,
                razorpay_order_id=razorpay_order["id"],
                amount=total_amount,
                currency="INR",
                status="Created",
            )

            request.session["pending_order_id"] = order.id

            return JsonResponse(
                {
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "razorpay_order_id": razorpay_order["id"],
                    "amount": int(total_amount * 100),
                    "currency": "INR",
                    "razorpay_key_id": settings.RAZORPAY_KEY_ID,
                }
            )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@login_required
@require_POST
def verify_payment(request):
    try:
        data = json.loads(request.body)
        razorpay_payment_id = data.get("razorpay_payment_id")
        razorpay_order_id = data.get("razorpay_order_id")
        razorpay_signature = data.get("razorpay_signature")

        if not all([razorpay_payment_id, razorpay_order_id, razorpay_signature]):
            return JsonResponse({"error": "Missing payment data"}, status=400)

        payment = get_object_or_404(Payment, razorpay_order_id=razorpay_order_id)
        order = payment.order

        if order.user != request.user:
            return JsonResponse({"error": "Unauthorized"}, status=403)

        if payment.status == "Successful":
            return JsonResponse(
                {"status": "already_verified", "redirect_url": f"/orders/payment/success/?order_number={order.order_number}"}
            )

        client = get_razorpay_client()
        if client is None:
            return JsonResponse({"error": "Razorpay SDK not installed"}, status=500)

        try:
            client.utility.verify_payment_signature(
                {
                    "razorpay_order_id": razorpay_order_id,
                    "razorpay_payment_id": razorpay_payment_id,
                    "razorpay_signature": razorpay_signature,
                }
            )
        except razorpay.errors.SignatureVerificationError:
            payment.status = "Failed"
            payment.razorpay_payment_id = razorpay_payment_id
            payment.razorpay_signature = razorpay_signature
            payment.save()

            order.payment_status = "Failed"
            order.status = "Cancelled"
            order.save()

            return JsonResponse(
                {
                    "error": "Payment verification failed",
                    "redirect_url": f"/orders/payment/failed/?order_number={order.order_number}",
                },
                status=400,
            )

        with transaction.atomic():
            payment.razorpay_payment_id = razorpay_payment_id
            payment.razorpay_signature = razorpay_signature
            payment.status = "Successful"
            payment.save()

            order.payment_status = "Paid"
            order.status = "Confirmed"
            order.save()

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

    except Payment.DoesNotExist:
        return JsonResponse({"error": "Invalid payment"}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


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
        Order, order_number=order_number, user=request.user
    ).prefetch_related("items__product")
    context = {"order": order}
    return render(request, "orders/order_detail.html", context)


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET
    if not webhook_secret:
        return HttpResponseBadRequest("Webhook secret not configured")

    signature = request.headers.get("X-Razorpay-Signature")
    if not signature:
        return HttpResponseBadRequest("Missing signature")

    payload = request.body
    expected_signature = hmac.new(
        webhook_secret.encode(), payload, hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        return HttpResponseBadRequest("Invalid signature")

    try:
        event = json.loads(payload)
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")

    event_type = event.get("event")
    payload_data = event.get("payload", {})

    if event_type == "payment.captured":
        handle_payment_captured(payload_data)
    elif event_type == "payment.failed":
        handle_payment_failed(payload_data)
    elif event_type == "order.paid":
        handle_order_paid(payload_data)

    return HttpResponse(status=200)


def handle_payment_captured(payload):
    payment_entity = payload.get("payment", {}).get("entity", {})
    razorpay_payment_id = payment_entity.get("id")
    razorpay_order_id = payment_entity.get("order_id")

    if not razorpay_payment_id or not razorpay_order_id:
        return

    try:
        payment = Payment.objects.get(razorpay_order_id=razorpay_order_id)
    except Payment.DoesNotExist:
        return

    if payment.status == "Successful":
        return

    payment.razorpay_payment_id = razorpay_payment_id
    payment.status = "Successful"
    payment.save()

    order = payment.order
    order.payment_status = "Paid"
    order.status = "Confirmed"
    order.save()


def handle_payment_failed(payload):
    payment_entity = payload.get("payment", {}).get("entity", {})
    razorpay_payment_id = payment_entity.get("id")
    razorpay_order_id = payment_entity.get("order_id")

    if not razorpay_payment_id or not razorpay_order_id:
        return

    try:
        payment = Payment.objects.get(razorpay_order_id=razorpay_order_id)
    except Payment.DoesNotExist:
        return

    if payment.status == "Failed":
        return

    payment.razorpay_payment_id = razorpay_payment_id
    payment.status = "Failed"
    payment.save()

    order = payment.order
    order.payment_status = "Failed"
    order.status = "Cancelled"
    order.save()


def handle_order_paid(payload):
    order_entity = payload.get("order", {}).get("entity", {})
    razorpay_order_id = order_entity.get("id")

    if not razorpay_order_id:
        return

    try:
        payment = Payment.objects.get(razorpay_order_id=razorpay_order_id)
    except Payment.DoesNotExist:
        return

    if payment.status == "Successful":
        return

    payment.status = "Successful"
    payment.save()

    order = payment.order
    order.payment_status = "Paid"
    order.status = "Confirmed"
    order.save()