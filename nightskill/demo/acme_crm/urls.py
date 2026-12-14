from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

admin.site.site_header = "Acme CRM"
admin.site.site_title = "Acme CRM"
admin.site.index_title = "Customers and orders"

urlpatterns = [path("admin/", admin.site.urls), path("", RedirectView.as_view(url="/admin/"))]
