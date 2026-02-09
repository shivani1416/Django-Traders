from django.urls import path

from . import views
from .views import ProductDetailView, ProductListView

urlpatterns = [
    # region Home Page URLs
    # Home page for App.
    path(route="", view=views.home, name="home"),
    # Home page for DjTraders.
    path(
        route="DjTraders/",
        view=views.home,
        name="DjTraders.Home",
    ),
    # endregion Home Page URLs
    # region Authentication URLs
    path("login/", views.customer_login, name="customer_login"),
    path("logout/", views.customer_logout, name="customer_logout"),
    path("employee/login/", views.employee_login, name="employee_login"),
    path("employee/logout/", views.employee_logout, name="employee_logout"),
    # endregion Authentication URLs
    # region Customer URLs
    # url for Customer List View.
    path(
        route="DjTraders/Customers",
        view=views.CustomerListView.as_view(),
        name="DjangoTraders.Customers",
    ),
    # URL for Customer Detail View.
    path(
        route="DjTraders/Customer/<str:customer_id>/",
        view=views.CustomerDetailView.as_view(),
        name="DjangoTraders.CustomerDetail",
    ),
    # URL for Customer Create View.
    path(
        "customers/create/",
        views.CustomerCreateView.as_view(),
        name="DjangoTraders.CustomerCreate",
    ),
    # URL for Customer Update View.
    path(
        "customers/<str:customer_id>/edit/",
        views.CustomerUpdateView.as_view(),
        name="DjangoTraders.CustomerEdit",
    ),
    # URL for Customer Delete View.
    path(
        "customers/<str:customer_id>/delete/",
        views.CustomerDeleteView.as_view(),
        name="DjangoTraders.CustomerDelete",
    ),
    # AJAX endpoint for Monthly Orders Data
    path(
        "customers/<str:customer_id>/monthly-orders/<int:year>/",
        views.get_monthly_orders_ajax,
        name="DjangoTraders.MonthlyOrders",
    ),
    # AJAX endpoint for Monthly Category Data
    path(
        "customers/<str:customer_id>/monthly-category/<path:category_name>/",
        views.get_monthly_category_ajax,
        name="DjangoTraders.MonthlyCategory",
    ),
    # AJAX endpoints for Customer Summary
    path(
        "customers/<str:customer_id>/ajax/summary/",
        views.customer_summary_ajax,
        name="DjangoTraders.CustomerSummaryAjax",
    ),
    # AJAX endpoint for Customer Contact
    path(
        "customers/<str:customer_id>/ajax/contact/",
        views.customer_contact_ajax,
        name="DjangoTraders.CustomerContactAjax",
    ),
    # AJAX endpoint for Customer Orders
    path(
        "customers/<str:customer_id>/ajax/orders/",
        views.customer_orders_ajax,
        name="DjangoTraders.CustomerOrdersAjax",
    ),
    # AJAX endpoint for Customer Products
    path(
        "customers/<str:customer_id>/ajax/products/",
        views.customer_products_ajax,
        name="DjangoTraders.CustomerProductsAjax",
    ),
    # AJAX endpoint for Customer Time Series Analysis
    path(
        "customers/<str:customer_id>/ajax/timeseries/",
        views.customer_timeseries_ajax,
        name="DjangoTraders.CustomerTimeSeriesAjax",
    ),
    # Small AI demo page for students
    path(
        "DjTraders/Customer/<str:customer_id>/data-analysis/",
        views.customer_data_analysis_demo,
        name="DjangoTraders.CustomerDataAnalysis",
    ),
    # endregion Customer Views
    # region Employee URLs
    # URL for Employee Detail View
    path(
        route="DjTraders/Employee/<int:employee_id>/",
        view=views.EmployeeDetailView.as_view(),
        name="DjangoTraders.EmployeeDetail",
    ),
    # AJAX endpoints for employee tab content loading
    # Summary tab
    path(
        "employees/<int:employee_id>/ajax/summary/",
        views.employee_summary_ajax,
        name="DjangoTraders.EmployeeSummaryAjax",
    ),
    # Contact tab
    path(
        "employees/<int:employee_id>/ajax/contact/",
        views.employee_contact_ajax,
        name="DjangoTraders.EmployeeContactAjax",
    ),
    # Orders tab
    path(
        "employees/<int:employee_id>/ajax/orders/",
        views.employee_orders_ajax,
        name="DjangoTraders.EmployeeOrdersAjax",
    ),
    # Customers tab
    path(
        "employees/<int:employee_id>/ajax/customers/",
        views.employee_customers_ajax,
        name="DjangoTraders.EmployeeCustomersAjax",
    ),
    # Products tab
    path(
        "employees/<int:employee_id>/ajax/products/",
        views.employee_products_ajax,
        name="DjangoTraders.EmployeeProductsAjax",
    ),
    # endregion Employee URLs
    # region Order URLs
    path(
        route="orders/<int:order_id>/",
        view=views.OrderDetailView.as_view(),
        name="DjangoTraders.OrderDetail",
    ),
    # Order URLs
    path(
        route="customers/<str:customer_id>/orders/place/",
        view=views.OrderCreateView.as_view(),
        name="DjangoTraders.OrderCreate",
    ),
    # Alternative order URL using session (no customer_id required)
    path(
        route="orders/place/",
        view=views.OrderCreateView.as_view(),
        name="DjangoTraders.OrderCreateSession",
    ),
    # Add to shopping cart from product
    path(
        route="products/<int:product_id>/cart/",
        view=views.add_to_shopping_cart,
        name="DjangoTraders.AddToCart",
    ),
    # endregion Order URLs
    # region Products URLs- Class-based views
    path(
        route="products/", view=ProductListView.as_view(), name="DjangoTraders.Products"
    ),
    path(
        route="products/<int:product_id>/",
        view=ProductDetailView.as_view(),
        name="DjangoTraders.ProductDetail",
    ),
    # endregion Products URLs - Class-based views
    # region Market Basket Analysis URLs
    path(
        route="DjTraders/MarketBasket/",
        view=views.market_basket_analysis,
        name="DjangoTraders.MarketBasket",
    ),
    # endregion Market Basket Analysis URLs
    # region Customer Segmentation URLs
    path(
        route="DjTraders/Segmentation/",
        view=views.customer_segmentation,
        name="DjangoTraders.Segmentation",
    ),
    # endregion Customer Segmentation URLs
    # region Product Recommendations URLs
    path(
        route="DjTraders/Customer/<str:customer_id>/recommendations/",
        view=views.product_recommendations_view,
        name="DjangoTraders.CustomerRecommendations",
    ),
    path(
        route="DjTraders/Product/<int:product_id>/similar/",
        view=views.similar_products_view,
        name="DjangoTraders.SimilarProducts",
    ),
    # endregion Product Recommendations URLs
    # region Supplier URLs
    # Adding a function based view for the supplier detail.
    path(
        route="supplier/<int:supplier_id>/modal/",
        view=views.supplier_detail_modal,
        name="supplier_detail_modal",
    ),
    # endregion Supplier URLs
]
