from django.contrib import admin
from .models import Products


@admin.register(Products)
class ProductsAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "stock", "category", "is_available", "created_at")
    list_filter = ("category", "is_available")
    search_fields = ("name", "description")
    list_editable = ("price", "stock", "is_available")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)