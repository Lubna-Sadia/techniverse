from django.urls import path
from . import frontend_views

urlpatterns = [
    path('', frontend_views.home, name='home'),
    path('products/', frontend_views.product_list, name='product_list'),
    path('products/<slug:slug>/', frontend_views.product_detail, name='product_detail'),
    path('compare/', frontend_views.compare_view, name='compare'),
]
