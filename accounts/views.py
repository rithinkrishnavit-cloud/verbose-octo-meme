from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from products.models import Products
from .models import UserProfile, Wishlist, WishlistItem


def register(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not all([name, email, password, confirm_password]):
            messages.error(request, 'All fields are required.')
            return render(request, 'accounts/register.html')

        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'accounts/register.html')

        if User.objects.filter(username=email).exists():
            messages.error(request, 'An account with this email already exists.')
            return render(request, 'accounts/register.html')

        user = User.objects.create_user(
            username=email,
            first_name=name,
            email=email,
            password=password
        )
        UserProfile.objects.create(user=user)
        Wishlist.objects.create(user=user)
        messages.success(request, 'Account created successfully. Please login.')
        return redirect('user_login')

    return render(request, 'accounts/register.html')


def user_login(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        if not email or not password:
            messages.error(request, 'Email and password are required.')
            return render(request, 'accounts/login.html')

        user = authenticate(request, username=email, password=password)

        if user is not None:
            login(request, user)
            next_url = request.GET.get('next', 'home')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid email or password.')
            return render(request, 'accounts/login.html')

    return render(request, 'accounts/login.html')


def user_logout(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('home')


@login_required
def profile(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        profile.phone = request.POST.get('phone', '').strip()
        profile.address = request.POST.get('address', '').strip()
        profile.city = request.POST.get('city', '').strip()
        profile.state = request.POST.get('state', '').strip()
        profile.postal_code = request.POST.get('postal_code', '').strip()
        profile.save()

        request.user.first_name = request.POST.get('name', '').strip()
        request.user.email = request.POST.get('email', '').strip()
        request.user.save()

        messages.success(request, 'Profile updated successfully.')
        return redirect('profile')

    context = {
        'profile': profile,
    }
    return render(request, 'accounts/profile.html', context)


@login_required
@require_POST
def wishlist_add(request, product_id):
    product = get_object_or_404(Products, id=product_id)
    wishlist, created = Wishlist.objects.get_or_create(user=request.user)

    item, created = WishlistItem.objects.get_or_create(
        wishlist=wishlist,
        product=product
    )

    if created:
        return JsonResponse({
            'success': True,
            'message': 'Added to wishlist',
            'wishlist_count': wishlist.items.count(),
            'action': 'added'
        })
    else:
        return JsonResponse({
            'success': True,
            'message': 'Already in wishlist',
            'wishlist_count': wishlist.items.count(),
            'action': 'exists'
        })


@login_required
@require_POST
def wishlist_remove(request, product_id):
    product = get_object_or_404(Products, id=product_id)
    wishlist = getattr(request.user, 'wishlist', None)

    if wishlist:
        WishlistItem.objects.filter(wishlist=wishlist, product=product).delete()
        return JsonResponse({
            'success': True,
            'message': 'Removed from wishlist',
            'wishlist_count': wishlist.items.count(),
            'action': 'removed'
        })

    return JsonResponse({
        'success': False,
        'error': 'Wishlist not found'
    })


@login_required
def wishlist_view(request):
    wishlist, created = Wishlist.objects.get_or_create(user=request.user)
    wishlist_items = wishlist.items.select_related('product').all()

    context = {
        'wishlist_items': wishlist_items,
    }
    return render(request, 'accounts/wishlist.html', context)