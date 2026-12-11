from django.contrib import admin
from .models import UserProfile, Wishlist, WishlistItem


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "phone", "city", "state", "created_at")
    list_filter = ("city", "state", "created_at")
    search_fields = ("user__username", "user__email", "phone")
    readonly_fields = ("created_at", "updated_at")


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at", "item_count")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("created_at", "updated_at")

    def item_count(self, obj):
        return obj.items.count()
    item_count.short_description = "Items"


@admin.register(WishlistItem)
class WishlistItemAdmin(admin.ModelAdmin):
    list_display = ("wishlist", "product", "added_at")
    list_filter = ("added_at",)
    search_fields = ("wishlist__user__username", "product__name")
    readonly_fields = ("added_at",)