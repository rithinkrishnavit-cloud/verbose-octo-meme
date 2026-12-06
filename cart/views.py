from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from .models import Cart, CartItem
from products.models import Products


def get_cart(request):
    if request.user.is_authenticated:
        cart, created = Cart.objects.get_or_create(user=request.user)
    else:
        if not request.session.session_key:
            request.session.create()
        session_key = request.session.session_key
        cart, created = Cart.objects.get_or_create(session_key=session_key)
    return cart


def add_to_cart(request, product_id):
    product = get_object_or_404(Products, id=product_id)
    cart = get_cart(request)

    cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)

    if not created:
        cart_item.quantity += 1
        cart_item.save()

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        cart_count = sum(item.quantity for item in CartItem.objects.filter(cart=cart))
        return JsonResponse({
            'success': True,
            'cart_count': cart_count,
            'message': 'Added to cart'
        })

    return redirect('cart')


@require_POST
def update_cart(request, item_id):
    cart = get_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)

    import json
    data = json.loads(request.body)
    quantity = int(data.get('quantity', 1))

    if quantity > 0:
        if quantity > cart_item.product.stock:
            return JsonResponse({
                'success': False,
                'error': f'Only {cart_item.product.stock} items available'
            })
        cart_item.quantity = quantity
        cart_item.save()
    else:
        cart_item.delete()

    cart_items = CartItem.objects.filter(cart=cart)
    subtotal = sum(item.product.price * item.quantity for item in cart_items)
    total = subtotal
    cart_count = sum(item.quantity for item in cart_items)

    return JsonResponse({
        'success': True,
        'subtotal': str(subtotal),
        'total': str(total),
        'cart_count': cart_count,
        'item_subtotal': str(cart_item.product.price * quantity) if quantity > 0 else '0'
    })


@require_POST
def remove_from_cart(request, item_id):
    cart = get_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
    cart_item.delete()

    cart_items = CartItem.objects.filter(cart=cart)
    subtotal = sum(item.product.price * item.quantity for item in cart_items)
    total = subtotal
    cart_count = sum(item.quantity for item in cart_items)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'success': True,
            'subtotal': str(subtotal),
            'total': str(total),
            'cart_count': cart_count
        })

    return redirect('cart')


def cart(request):
    cart = get_cart(request)
    cart_items = CartItem.objects.filter(cart=cart).select_related('product')

    total = sum(item.product.price * item.quantity for item in cart_items)

    return render(request, 'cart/cart.html', {'cart_items': cart_items, 'total': total})