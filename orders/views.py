from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
from django.contrib import messages
from django.http import HttpResponseForbidden, JsonResponse
from products.models import Products
from cart.models import Cart, CartItem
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
    cart_items = CartItem.objects.filter(cart=cart).select_related('product')

    if not cart_items.exists():
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    for item in cart_items:
        if not item.product.is_available or item.product.stock < item.quantity:
            messages.error(request, f"Product '{item.product.name}' is not available in the requested quantity.")
            return redirect('cart')

    total = sum(item.product.price * item.quantity for item in cart_items)

    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        postal_code = request.POST.get('postal_code', '').strip()

        errors = {}
        if not full_name:
            errors['full_name'] = 'Full name is required.'
        if not email:
            errors['email'] = 'Email is required.'
        if not phone:
            errors['phone'] = 'Phone number is required.'
        if not address:
            errors['address'] = 'Address is required.'
        if not city:
            errors['city'] = 'City is required.'
        if not state:
            errors['state'] = 'State is required.'
        if not postal_code:
            errors['postal_code'] = 'Postal code is required.'

        if errors:
            return render(request, 'orders/checkout.html', {
                'cart_items': cart_items,
                'total': total,
                'errors': errors,
                'form_data': request.POST,
            })

        return create_order(request, cart, cart_items, total, {
            'full_name': full_name,
            'email': email,
            'phone': phone,
            'address': address,
            'city': city,
            'state': state,
            'postal_code': postal_code,
        })

    return render(request, 'orders/checkout.html', {
        'cart_items': cart_items,
        'total': total,
    })


@login_required
@transaction.atomic
def create_order(request, cart, cart_items, total, delivery_info):
    try:
        with transaction.atomic():
            order = Order.objects.create(
                user=request.user,
                full_name=delivery_info['full_name'],
                email=delivery_info['email'],
                phone=delivery_info['phone'],
                address=delivery_info['address'],
                city=delivery_info['city'],
                state=delivery_info['state'],
                postal_code=delivery_info['postal_code'],
                total_amount=Decimal(str(total)),
            )

            for item in cart_items:
                product = item.product
                if not product.is_available or product.stock < item.quantity:
                    raise ValueError(f"Product '{product.name}' is not available in the requested quantity.")

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    product_name=product.name,
                    product_price=product.price,
                    quantity=item.quantity,
                )

            Payment.objects.create(
                order=order,
                amount=Decimal(str(total)),
            )

        return redirect('mock_payment', order_number=order.order_number)

    except Exception as e:
        messages.error(request, f"Error creating order: {str(e)}")
        return redirect('checkout')


@login_required
def mock_payment(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = get_object_or_404(Payment, order=order)

    if payment.status == 'Successful':
        return redirect('payment_success')
    if payment.status == 'Failed':
        return redirect('payment_failed')

    return render(request, 'orders/mock_payment.html', {
        'order': order,
        'payment': payment,
    })


@login_required
@require_POST
@transaction.atomic
def process_payment(request, action, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    payment = get_object_or_404(Payment, order=order)

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json'

    if payment.status == 'Successful':
        if is_ajax:
            return JsonResponse({
                'status': 'success',
                'message': 'Payment already processed successfully.',
                'redirect_url': '/orders/payment/success/'
            })
        messages.info(request, "This payment has already been processed successfully.")
        return redirect('payment_success')

    if payment.status == 'Failed' and action != 'cancel':
        if is_ajax:
            return JsonResponse({
                'status': 'error',
                'message': 'This payment has already failed. Please create a new order.',
                'redirect_url': '/orders/payment/failed/'
            }, status=400)
        messages.error(request, "This payment has already failed. Please create a new order.")
        return redirect('payment_failed')

    if action == 'success':
        return process_successful_payment(request, order, payment, is_ajax)
    elif action == 'failed':
        return process_failed_payment(request, order, payment, is_ajax)
    elif action == 'cancel':
        return process_cancelled_payment(request, order, payment, is_ajax)
    else:
        if is_ajax:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid payment action.'
            }, status=400)
        messages.error(request, "Invalid payment action.")
        return redirect('mock_payment', order_number=order_number)


@transaction.atomic
def process_successful_payment(request, order, payment, is_ajax=False):
    try:
        with transaction.atomic():
            order_items = order.items.select_related('product').all()

            for item in order_items:
                if item.product:
                    product = Products.objects.select_for_update().get(pk=item.product.pk)
                    if product.stock < item.quantity:
                        raise ValueError(f"Insufficient stock for '{product.name}'.")
                    product.stock -= item.quantity
                    product.save()

            payment.status = 'Successful'
            payment.save()

            order.payment_status = 'Paid'
            order.status = 'Confirmed'
            order.save()

            cart = get_cart(request)
            CartItem.objects.filter(cart=cart).delete()

        if is_ajax:
            return JsonResponse({
                'status': 'success',
                'message': 'Payment completed successfully.',
                'redirect_url': '/orders/payment/success/'
            })

        messages.success(request, "Payment successful! Your order has been confirmed.")
        return redirect('payment_success')

    except Exception as e:
        if is_ajax:
            return JsonResponse({
                'status': 'error',
                'message': f'Payment processing failed: {str(e)}'
            }, status=400)
        messages.error(request, f"Payment processing failed: {str(e)}")
        return redirect('mock_payment', order_number=order.order_number)


@transaction.atomic
def process_failed_payment(request, order, payment, is_ajax=False):
    try:
        with transaction.atomic():
            payment.status = 'Failed'
            payment.save()

            order.payment_status = 'Failed'
            order.status = 'Cancelled'
            order.save()

        if is_ajax:
            return JsonResponse({
                'status': 'success',
                'message': 'Payment failed. Your order has been cancelled.',
                'redirect_url': '/orders/payment/failed/'
            })

        messages.error(request, "Payment failed. Your order has been cancelled.")
        return redirect('payment_failed')

    except Exception as e:
        if is_ajax:
            return JsonResponse({
                'status': 'error',
                'message': f'Error processing payment: {str(e)}'
            }, status=400)
        messages.error(request, f"Error processing payment: {str(e)}")
        return redirect('mock_payment', order_number=order.order_number)


@transaction.atomic
def process_cancelled_payment(request, order, payment, is_ajax=False):
    try:
        with transaction.atomic():
            payment.status = 'Failed'
            payment.save()

            order.payment_status = 'Failed'
            order.status = 'Cancelled'
            order.save()

        if is_ajax:
            return JsonResponse({
                'status': 'success',
                'message': 'Payment cancelled. Your order has been cancelled.',
                'redirect_url': '/orders/payment/failed/'
            })

        messages.warning(request, "Payment cancelled. Your order has been cancelled.")
        return redirect('payment_failed')

    except Exception as e:
        if is_ajax:
            return JsonResponse({
                'status': 'error',
                'message': f'Error processing cancellation: {str(e)}'
            }, status=400)
        messages.error(request, f"Error processing cancellation: {str(e)}")
        return redirect('mock_payment', order_number=order.order_number)


@login_required
def payment_success(request):
    recent_order = Order.objects.filter(user=request.user, payment_status='Paid').order_by('-created_at').first()
    return render(request, 'orders/payment_success.html', {'order': recent_order})


@login_required
def payment_failed(request):
    recent_order = Order.objects.filter(user=request.user, payment_status='Failed').order_by('-created_at').first()
    return render(request, 'orders/payment_failed.html', {'order': recent_order})


@login_required
def order_history(request):
    orders = Order.objects.filter(user=request.user).prefetch_related('items', 'payment')
    return render(request, 'orders/order_history.html', {'orders': orders})


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    return render(request, 'orders/order_detail.html', {'order': order})