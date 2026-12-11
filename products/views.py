from django.shortcuts import render, get_object_or_404
from django.core.paginator import Paginator
from django.db.models import Q
from .models import Products


def home(request):
    category = request.GET.get('category')

    if category:
        products = Products.objects.filter(category=category, is_available=True)
    else:
        products = Products.objects.filter(is_available=True)

    featured_products = products[:8]
    new_arrivals = Products.objects.filter(is_available=True).order_by('-created_at')[:8]
    best_sellers = Products.objects.filter(is_available=True).order_by('?')[:8]

    categories = [
        {'name': 'T-Shirts', 'slug': 'T-Shirts'},
        {'name': 'Shirts', 'slug': 'Shirts'},
        {'name': 'Jeans', 'slug': 'Jeans'},
        {'name': 'Shorts', 'slug': 'Shorts'},
        {'name': 'Hoodies', 'slug': 'Hoodies'},
        {'name': 'Polo-Shirts', 'slug': 'Polo-Shirts'},
        {'name': 'Caps', 'slug': 'Caps'},
    ]

    context = {
        'products': featured_products,
        'new_arrivals': new_arrivals,
        'best_sellers': best_sellers,
        'categories': categories,
        'selected_category': category,
    }
    return render(request, 'products/home.html', context)


def product_list(request):
    queryset = Products.objects.filter(is_available=True)

    category = request.GET.get('category')
    if category:
        queryset = queryset.filter(category=category)

    search_query = request.GET.get('q')
    if search_query:
        queryset = queryset.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query)
        )

    sort = request.GET.get('sort', 'newest')
    if sort == 'price_asc':
        queryset = queryset.order_by('price')
    elif sort == 'price_desc':
        queryset = queryset.order_by('-price')
    elif sort == 'name_asc':
        queryset = queryset.order_by('name')
    elif sort == 'name_desc':
        queryset = queryset.order_by('-name')
    else:
        queryset = queryset.order_by('-created_at')

    paginator = Paginator(queryset, 12)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    categories = [
        {'name': 'T-Shirts', 'slug': 'T-Shirts'},
        {'name': 'Shirts', 'slug': 'Shirts'},
        {'name': 'Jeans', 'slug': 'Jeans'},
        {'name': 'Shorts', 'slug': 'Shorts'},
        {'name': 'Hoodies', 'slug': 'Hoodies'},
        {'name': 'Polo-Shirts', 'slug': 'Polo-Shirts'},
        {'name': 'Caps', 'slug': 'Caps'},
    ]

    context = {
        'page_obj': page_obj,
        'categories': categories,
        'selected_category': category,
        'search_query': search_query,
        'current_sort': sort,
        'total_products': queryset.count(),
    }
    return render(request, 'products/product_list.html', context)


def product_detail(request, product_id):
    product = get_object_or_404(Products, id=product_id, is_available=True)

    related_products = Products.objects.filter(
        category=product.category,
        is_available=True
    ).exclude(id=product.id)[:4]

    context = {
        'product': product,
        'related_products': related_products,
    }
    return render(request, 'products/product_detail.html', context)