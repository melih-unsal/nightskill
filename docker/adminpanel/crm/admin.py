from django.contrib import admin

from .models import Customer, Order


class OrderInline(admin.TabularInline):
    model = Order
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "company", "city", "status")
    list_filter = ("status", "city")
    search_fields = ("name", "email", "company")
    inlines = [OrderInline]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "product", "quantity", "total", "status")
    list_filter = ("status",)
    search_fields = ("product", "customer__name")
    list_editable = ("status",)
