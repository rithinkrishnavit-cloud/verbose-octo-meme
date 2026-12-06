import json  # (not used in this file right now)
from decimal import Decimal  # (not used in this file right now)

# render    -> shows an HTML template
# redirect  -> sends the user to another URL / page
# get_object_or_404 -> gets one database row, or shows a "404 Not Found" page
from django.shortcuts import render, redirect, get_object_or_404

# login_required -> only logged-in users can open the view
from django.contrib.auth.decorators import login_required

# messages -> small popup messages shown to the user (error, info, success)
from django.contrib import messages

# JsonResponse -> sends data back as JSON (used by JavaScript / AJAX calls)
from django.http import (
    JsonResponse,
    HttpResponseBadRequest,
)  # HttpResponseBadRequest is not used

from django.views.decorators.csrf import (
    csrf_exempt,
)  # (not used in this file right now)

# require_POST -> the view only accepts POST requests (form submit / AJAX POST)
from django.views.decorators.http import require_POST

# transaction -> makes many database changes happen together (all or nothing)
from django.db import transaction

from django.conf import settings  # (not used in this file right now)
from django.utils import timezone  # (not used in this file right now)

# Our own models (database tables)
from cart.models import Cart, CartItem
from products.models import Products  # (not used in this file right now)
from .models import Order, OrderItem, Payment



def get_cart(request):
    """
    Get the current user's cart. If the cart does not exist, create a new one.

    - Logged-in user  -> cart is linked to the user.
    - Guest user      -> cart is linked to the session key (browser session).
    """
    if request.user.is_authenticated:
        # get_or_create returns (object, created)
        # created = True if a new row was made, False if it already existed
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        # A guest needs a session key. If there is none, create a session first.
        if not request.session.session_key:
            request.session.create()
        session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart


# Runs when the user clicks "Checkout" on the cart page.
#
# What it does:
# - Makes sure the user is logged in (login_required)
# - Gets the items in the cart
# - Checks the cart is not empty
# - Checks every product is available and has enough stock
# - Calculates the total amount
# - Opens the checkout HTML page
@login_required
def checkout(request):
    # Get this user's cart and all the items inside it
    cart = get_cart(request)
    # select_related("product") loads product details in the same query (faster)
    cart_items = CartItem.objects.filter(cart=cart).select_related("product")

    # Step 1: If the cart has no items, show an error and go back to the cart
    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect("cart")

    # Step 2: Check stock for every item
    for item in cart_items:
        # Not available OR stock is less than the quantity the user wants
        if not item.product.is_available or item.product.stock < item.quantity:
            messages.error(
                request,
                f"Product '{item.product.name}' is not available in the requested quantity.",
            )
            return redirect("cart")

    # Step 3: Total = sum of (price x quantity) for all items
    total = sum(item.product.price * item.quantity for item in cart_items)

    # Step 4: Send data to the HTML template and show the checkout page
    context = {
        "cart_items": cart_items,
        "total": total,
    }
    return render(request, "orders/checkout.html", context)


# Runs when the customer fills the delivery details on the checkout page
# and submits the order (usually through JavaScript / AJAX).
#
# Four main tasks:
# 1. Check that the cart has products.
# 2. Read the delivery details from the form.
# 3. Create Order, OrderItem and Payment records in the database.
# 4. Send back the URL of the mock payment page to the frontend.
@login_required
@require_POST  # only POST requests are allowed
def create_order(request):
    cart = get_cart(request)
    cart_items = CartItem.objects.filter(cart=cart).select_related("product")

    # Task 1: cart must not be empty
    if not cart_items.exists():
        return JsonResponse({"error": "Cart is empty"}, status=400)

    # Check stock again (stock may have changed since the checkout page opened)
    for item in cart_items:
        if not item.product.is_available or item.product.stock < item.quantity:
            return JsonResponse(
                {"error": f"Product '{item.product.name}' is not available"}, status=400
            )

    # Task 2: read delivery details from the submitted form
    # .get("name", "") -> use empty text if the field is missing
    # .strip()         -> remove extra spaces at start and end
    full_name = request.POST.get("full_name", "").strip()
    email = request.POST.get("email", "").strip()
    phone = request.POST.get("phone", "").strip()
    address = request.POST.get("address", "").strip()
    city = request.POST.get("city", "").strip()
    state = request.POST.get("state", "").strip()
    postal_code = request.POST.get("postal_code", "").strip()

    # All fields are required. all([...]) is False if any value is empty.
    if not all([full_name, email, phone, address, city, state, postal_code]):
        return JsonResponse({"error": "All fields are required"}, status=400)

    # Calculate the total price of the order
    total_amount = sum(item.product.price * item.quantity for item in cart_items)

    try:
        # transaction.atomic() = all database changes inside succeed together,
        # or if any error happens, ALL are undone (rolled back).
        with transaction.atomic():
            # Task 3a: create the main Order row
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
                status="Pending",  # order not confirmed yet
                payment_status="Pending",  # payment not done yet
            )

            # Task 3b: create one OrderItem for every cart item
            # We copy the product name and price, so old orders keep the
            # original values even if the product changes later.
            for item in cart_items:
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    product_name=item.product.name,
                    product_price=item.product.price,
                    quantity=item.quantity,
                )

            # Task 3c: create the Payment record (mock payment, in INR)
            Payment.objects.create(
                order=order,
                amount=total_amount,
                currency="INR",
                payment_method="Mock",
                status="Created",
            )

            # Remember this order in the session while payment is pending
            request.session["pending_order_id"] = order.id

            # Task 4: send details back to the frontend (JavaScript)
            # The frontend will redirect the user to "redirect_url"
            return JsonResponse(
                {
                    "order_id": order.id,
                    "order_number": order.order_number,
                    "transaction_id": order.payment.transaction_id,
                    "amount": str(total_amount),  # converted to text for JSON
                    "currency": "INR",
                    "redirect_url": f"/orders/mock-payment/{order.order_number}/",
                }
            )

    except Exception as e:
        # If anything fails, send the error message back
        return JsonResponse({"error": str(e)}, status=500)



# Shows the fake payment page where the user can choose
# Success / Failed / Cancel.
@login_required
def mock_payment(request, order_number):
    # Get the order. user=request.user makes sure users can only open THEIR own orders.
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    # getattr(..., None) -> returns None if the order has no payment record
    payment = getattr(order, "payment", None)

    # No payment record -> show error and go back to checkout
    if not payment:
        messages.error(request, "Payment record not found.")
        return redirect("checkout")

    # Payment already done -> go straight to the success page
    if payment.status == "Successful":
        messages.info(request, "This payment has already been processed.")
        return redirect("payment_success", order_number=order.order_number)

    # Order already marked Paid -> go to the success page
    if order.payment_status == "Paid":
        return redirect("payment_success", order_number=order.order_number)

    # Otherwise show the mock payment page
    context = {
        "order": order,
        "payment": payment,
    }
    return render(request, "orders/mock_payment.html", context)



# Runs when the user clicks the "Success" button on the mock payment page.
#
# What it does:
# - Checks the order is not already processed
# - Checks stock one more time
# - Marks payment as Successful and order as Confirmed
# - Reduces product stock
# - Empties the cart
@login_required
@require_POST
def process_payment_success(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        return JsonResponse({"error": "Payment record not found"}, status=400)

    # Extra safety check: the order must belong to the logged-in user
    if order.user != request.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    # Already processed -> do nothing again (prevents double processing)
    if payment.status == "Successful":
        return JsonResponse(
            {
                "status": "already_processed",
                "redirect_url": f"/orders/payment/success/?order_number={order.order_number}",
            }
        )

    if order.payment_status == "Paid":
        return JsonResponse(
            {
                "status": "already_paid",
                "redirect_url": f"/orders/payment/success/?order_number={order.order_number}",
            }
        )

    # Check stock again for every item in the order.
    # If any product is out of stock now, fail the payment and cancel the order.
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
        # All changes below happen together (or none of them happen)
        with transaction.atomic():
            # Mark payment and order as successful
            payment.status = "Successful"
            payment.save()

            order.payment_status = "Paid"
            order.status = "Confirmed"
            order.save()

            # Reduce stock for every product that was ordered
            for item in order.items.all():
                product = item.product
                product.stock -= item.quantity
                # If stock reaches 0 (or less), mark the product as unavailable
                if product.stock <= 0:
                    product.is_available = False
                product.save()

            # Empty the user's cart (order is placed now)
            cart = get_cart(request)
            CartItem.objects.filter(cart=cart).delete()

            # Remove the pending order id from the session
            if "pending_order_id" in request.session:
                del request.session["pending_order_id"]

        # Tell the frontend to go to the success page
        return JsonResponse(
            {
                "status": "success",
                "redirect_url": f"/orders/payment/success/?order_number={order.order_number}",
            }
        )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)



# Runs when the user clicks the "Fail" button on the mock payment page.
# Marks the payment as Failed and cancels the order.
@login_required
@require_POST
def process_payment_failed(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        return JsonResponse({"error": "Payment record not found"}, status=400)

    if order.user != request.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    # Already finished (Successful or Failed) -> do not change it again
    if payment.status in ["Successful", "Failed"]:
        return JsonResponse(
            {
                "status": "already_processed",
                "redirect_url": f"/orders/payment/failed/?order_number={order.order_number}",
            }
        )

    # Mark payment failed and order cancelled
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



# Runs when the user clicks "Cancel" on the mock payment page.
# Works like process_payment_failed, but returns status "cancelled".
@login_required
@require_POST
def process_payment_cancel(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = getattr(order, "payment", None)

    if not payment:
        return JsonResponse({"error": "Payment record not found"}, status=400)

    if order.user != request.user:
        return JsonResponse({"error": "Unauthorized"}, status=403)

    # If payment was already successful, it cannot be cancelled
    if payment.status == "Successful":
        return JsonResponse(
            {
                "status": "already_paid",
                "redirect_url": f"/orders/payment/success/?order_number={order.order_number}",
            }
        )

    # Mark payment failed and order cancelled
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



# Shows the "Payment Successful" page.
# The order number comes from the URL, e.g. ?order_number=ORD123
@login_required
def payment_success(request):
    order_number = request.GET.get("order_number")  # read from the URL query
    order = get_object_or_404(Order, order_number=order_number, user=request.user)

    context = {"order": order}
    return render(request, "orders/payment_success.html", context)



# Shows the "Payment Failed" page.
@login_required
def payment_failed(request):
    order_number = request.GET.get("order_number")
    order = get_object_or_404(Order, order_number=order_number, user=request.user)

    context = {"order": order}
    return render(request, "orders/payment_failed.html", context)




# Shows a list of all orders made by the logged-in user.
@login_required
def order_history(request):
    # prefetch_related loads all items and products in advance (faster, fewer queries)
    orders = Order.objects.filter(user=request.user).prefetch_related("items__product")
    context = {"orders": orders}
    return render(request, "orders/order_history.html", context)




# Shows full details of ONE order (items, address, status).
@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        order_number=order_number,
        user=request.user,  # user can only see their own order
    )
    context = {"order": order}
    return render(request, "orders/order_detail.html", context)
