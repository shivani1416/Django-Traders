from django.contrib import messages
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .cart_utils import get_cart_items, clear_cart, add_to_cart
from .forms import (
    CustomerForm,
    OrderForm,
    OrderLineItemFormSet,
    CustomerLoginForm,
    EmployeeLoginForm,
)

from .models import (
    Customers,
    Employees,
    OrderDetails,
    Orders,
    Products,
    Suppliers,
)
from . import data_analysis
import pandas as pd


# Create your views here.
def home(request):
    """
    View function for the home page of the site.

    Renders the welcome page template with basic context data.
    """
    return render(
        request=request,
        template_name="DjangoTradersApp/welcome.html",
        context={"title": "Welcome to Django Traders"},
    )


# region Customer views

# region ClassBased CRUD Views


class CustomerListView(ListView):
    """
    ListView for customers with search functionality.

    Supports filtering by company name, contact title, and country.
    Provides dropdown data for form elements and maintains search state.
    Only accessible to employees.
    """

    model = Customers
    template_name = "DjangoTradersApp/Customers/Index.html"
    context_object_name = "customers"

    def dispatch(self, request, *args, **kwargs):
        """
        Restrict access to employees only.
        Customers cannot access the customer index page.
        """
        logged_in_customer_id = request.session.get("customer_id")
        logged_in_employee_id = request.session.get("employee_id")

        # If a customer is logged in, redirect them
        if logged_in_customer_id:
            messages.error(
                request, "Customers cannot access the customer list. Access denied."
            )
            return redirect(
                "DjangoTraders.CustomerDetail", customer_id=logged_in_customer_id
            )

        # If no employee is logged in, require login
        if not logged_in_employee_id:
            messages.warning(
                request, "Please login as an employee to view the customer list."
            )
            return redirect(f"{reverse('employee_login')}?next={request.path}")

        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        """
        Filter customers based on search parameters.

        Supports filtering by customer name, title, and country.
        All filters are case-insensitive and optional.
        """
        queryset = super().get_queryset()

        customer_search = self.request.GET.get("customer")
        if customer_search:
            queryset = queryset.filter(company_name__istartswith=customer_search)

        title_search = self.request.GET.get("title")
        if title_search:
            queryset = queryset.filter(contact_title__istartswith=title_search)

        country_search = self.request.GET.get("country")
        if country_search:
            queryset = queryset.filter(country__iexact=country_search)

        queryset = queryset.order_by("company_name")

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["search_country"] = self.request.GET.get("country", "")
        context["search_title"] = self.request.GET.get("title", "")
        context["available_countries"] = Customers.get_all_countries()

        # Check if in shopping cart mode (employee placing order with product in cart)
        context["shopping_cart_mode"] = self.request.session.get(
            "shopping_cart_mode", False
        )

        return context


class CustomerDetailView(DetailView):
    """
    DetailView for displaying customer information with related orders and products.
    Customers can only view their own detail page when logged in.
    """

    model = Customers
    template_name = "DjangoTradersApp/Customers/Detail.html"
    context_object_name = "customer"
    pk_url_kwarg = "customer_id"

    def dispatch(self, request, *args, **kwargs):
        """
        Check access permissions for customer detail page.
        - Employees can view any customer page
        - Customers can only view their own page
        - Non-authenticated users must login
        """
        # Get the customer being viewed
        customer_id = kwargs.get("customer_id")

        # Get session data
        logged_in_customer_id = request.session.get("customer_id")
        logged_in_employee_id = request.session.get("employee_id")

        # If employee is logged in, allow access to any customer
        if logged_in_employee_id:
            return super().dispatch(request, *args, **kwargs)

        # If customer is logged in, check if viewing their own page
        if logged_in_customer_id:
            if customer_id != logged_in_customer_id:
                messages.error(
                    request, "You can only view your own customer information."
                )
                return redirect(
                    "DjangoTraders.CustomerDetail", customer_id=logged_in_customer_id
                )
            return super().dispatch(request, *args, **kwargs)

        # No one is logged in - require login
        messages.warning(request, "Please login to view customer information.")
        return redirect(f"{reverse('customer_login')}?next={request.path}")

    def get_context_data(self, **kwargs) -> dict[str]:
        """Add customer orders and related data to context."""
        context = super().get_context_data(**kwargs)
        context["customer_orders"] = self.object.get_orders()
        context["order_count"] = self.object.get_order_count()
        context["ordered_products"] = self.object.get_ordered_products_with_quantity()

        # The customer object has a method to get annual orders plot data
        context["annual_orders"] = self.object.get_annual_orders_data()

        # Get years with orders for the dropdown
        context["years_with_orders"] = self.object.get_years_with_orders()

        # Get product category data for visualizations
        context["category_data"] = self.object.get_product_category_data()
        context["categories_purchased"] = self.object.get_categories_purchased()

        # Get customer summary statistics
        context["customer_summary"] = self.object.get_customer_summary()

        return context


# region Customer Create and Update views
"""
    I have left the Delete view at the end of this section for your reference.
    We will implement it in a different way than the other views.
"""


class CustomerCreateView(CreateView):
    """
    CreateView for adding new customers with form validation.
    """

    model = Customers
    template_name = "DjangoTradersApp/Customers/create.html"
    form_class = CustomerForm
    success_url = reverse_lazy("DjangoTraders.Customers")

    def form_valid(self, form):
        """Handle successful form submission with success message."""
        response = super().form_valid(form)
        messages.success(self.request, "Customer created successfully!")
        return response

    def form_invalid(self, form):
        """Method to handle invalid form submissions."""
        response = super().form_invalid(form)
        messages.error(self.request, "Please correct the errors below.")
        return response


class CustomerUpdateView(UpdateView):
    """UpdateView for editing customer information."""

    model = Customers
    form_class = CustomerForm
    template_name = "DjangoTradersApp/Customers/Edit.html"
    context_object_name = "customer"
    pk_url_kwarg = "customer_id"

    def get_success_url(self):
        """Redirect to customer detail page."""
        return reverse(
            "DjangoTraders.CustomerDetail",
            kwargs={"customer_id": self.object.customer_id},
        )

    def form_valid(self, form):
        """Handle successful form submission with change detection."""
        if not form.has_changed():
            messages.info(self.request, "No changes detected.")
            return redirect(self.get_success_url())

        response = super().form_valid(form)
        messages.success(
            self.request, f'Customer "{self.object.company_name}" updated successfully!'
        )
        return response

    def form_invalid(self, form):
        """Handle form validation errors."""
        messages.error(self.request, "Please correct the errors below.")
        return super().form_invalid(form)


class CustomerDeleteView(DeleteView):
    """
    DeleteView for customer deletion with referential integrity protection.

    Prevents deletion of customers with existing orders and provides
    appropriate error messaging.
        - Clear confirmation interface before destructive action
        - Informative error messages explaining why deletion failed
        - Appropriate redirects based on operation success or failure
        - Consistent messaging throughout the deletion workflow
    """

    model = Customers
    template_name = "DjangoTradersApp/Customers/delete.html"
    pk_url_kwarg = "customer_id"
    success_url = reverse_lazy("DjangoTraders.Customers")

    def delete(self, request, *args, **kwargs):
        """Delete customer with referential integrity checking and appropriate messaging."""
        self.object = self.get_object()
        company_name = self.object.company_name

        try:
            response = super().delete(request, *args, **kwargs)
            messages.success(
                self.request, f"Customer '{company_name}' deleted successfully!"
            )
            return response
        except IntegrityError:
            messages.error(
                self.request,
                f"Cannot delete '{company_name}' because they have existing orders.",
            )
            return redirect("DjangoTraders.CustomerDetail", customer_id=self.object.pk)


# endregion Customer Create and Update views

# endregion ClassBased CRUD Views

# region Customer Authentication


def customer_login(request):
    """Handle customer login"""
    # Redirect if already logged in
    if request.session.get("customer_id"):
        customer_id = request.session.get("customer_id")
        messages.info(request, "You are already logged in.")
        return redirect("DjangoTraders.CustomerDetail", customer_id=customer_id)

    # If the user submits a login form (POST)
    if request.method == "POST":
        form = CustomerLoginForm(request.POST)
        if form.is_valid():
            # if the form is valid, get the customer and password   .
            customer = form.cleaned_data["customer"]
            password = form.cleaned_data["password"]

            # Check if customer has a password set
            if not customer.Password:
                # If there is no password, then send the page back saying there is no password.
                messages.error(
                    request,
                    "Password not set for this account. Please contact support.",
                )
                return render(
                    request, "DjangoTradersApp/Customers/login.html", {"form": form}
                )

            # Check password
            if customer.check_password(password):
                # Logout employee if logged in (mutual exclusive login)
                if request.session.get("employee_id"):
                    employee_name = request.session.get("employee_name", "Employee")
                    messages.info(
                        request,
                        f"{employee_name} has been logged out to allow customer login.",
                    )

                # Clear all session data first
                request.session.flush()

                # Store customer info in session (persists until logout)
                request.session["customer_id"] = customer.customer_id
                request.session["customer_name"] = (
                    customer.contact_name or customer.company_name
                )
                request.session["company_name"] = customer.company_name

                messages.success(
                    request,
                    f"Welcome back, {customer.contact_name or customer.company_name}!",
                )

                # Redirect to next page or customer detail
                next_url = request.GET.get(
                    "next",
                    reverse(
                        "DjangoTraders.CustomerDetail",
                        kwargs={"customer_id": customer.customer_id},
                    ),
                )
                return redirect(next_url)
            else:
                messages.error(request, "Invalid password.")
    else:
        form = CustomerLoginForm()

    return render(
        request,
        "DjangoTradersApp/Customers/login.html",
        {
            "form": form,
        },
    )


def customer_logout(request):
    """Handle customer logout"""
    # Get customer name before clearing session
    customer_name = request.session.get("customer_name") or request.session.get(
        "company_name", "Customer"
    )

    # Clear all session data
    request.session.flush()

    # Show success message
    messages.success(
        request, f"Goodbye, {customer_name}! You have been logged out successfully."
    )

    # Redirect to home or login page
    return redirect("home")


# endregion Customer Authentication


# region AJAX views for Customer tabs
def customer_summary_ajax(request, customer_id):
    """
    AJAX endpoint to load customer summary tab content.
    Returns rendered HTML partial for the customer summary tab.

    Model method calls:
    - customer.get_customer_summary() (from Customers)
    """
    try:
        customer = get_object_or_404(Customers, customer_id=customer_id)
        customer_summary = customer.get_customer_summary()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Customers/_customer_summary.html",
            context={
                "customer": customer,
                "customer_summary": customer_summary,
            },
        ).content.decode("utf-8")

        # If there is no error, the function returns a JSON response with two objects: "success" and "html"
        # success is a boolean indicating whether the operation was successful (True in this case)
        # html contains the rendered HTML content of the template as a string
        return JsonResponse({"success": True, "html": html})

    # If an error occurs, the function returns a JSON response with two objects; "success" and "message"
    # success is a boolean indicating whether the operation was successful (False in this case)
    # message contains the error details - a string describing the error
    except Exception as e:
        return JsonResponse(
            {"success": False, "message": f"Error loading summary: {str(e)}"},
            status=500,
        )


def customer_contact_ajax(request, customer_id):
    """
    AJAX endpoint to load customer contact info tab content.
    Returns rendered HTML partial for the contact information tab.
    """
    try:
        customer = get_object_or_404(Customers, customer_id=customer_id)

        html = render(
            request=request,
            template_name="DjangoTradersApp/Customers/_contact_info.html",
            context={"customer": customer},
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "message": f"Error loading contact info: {str(e)}"},
            status=500,
        )


def get_monthly_orders_ajax(request, customer_id, year):
    """
    AJAX endpoint to get monthly order data for a specific customer and year.
    Returns JSON response with monthly data, chart HTML, and year total.

    Model method calls:
    - customer.get_monthly_orders_data(year) (from Customers)
    """
    try:
        customer = Customers.objects.get(customer_id=customer_id)
        monthly_data = customer.get_monthly_orders_data(year)

        if monthly_data:
            return JsonResponse({"success": True, "data": monthly_data})
        else:
            return JsonResponse(
                {"success": False, "message": f"No orders found for {year}."}
            )
    except Customers.DoesNotExist:
        return JsonResponse(
            {"success": False, "message": "Customer not found."}, status=404
        )
    except Exception as e:
        return JsonResponse(
            {"success": False, "message": f"Error: {str(e)}"}, status=500
        )


def get_monthly_category_ajax(request, customer_id, category_name):
    """
    AJAX endpoint to get monthly spending data for a specific customer and category.
    Returns JSON response with monthly data, chart HTML, and category total.

    Model method calls:
    - customer.get_monthly_category_data(category_name) (from Customers)
    """
    try:
        customer = Customers.objects.get(customer_id=customer_id)
        monthly_data = customer.get_monthly_category_data(category_name)

        if monthly_data:
            return JsonResponse({"success": True, "data": monthly_data})
        else:
            return JsonResponse(
                {
                    "success": False,
                    "message": f"No purchases found for {category_name}.",
                }
            )
    except Customers.DoesNotExist:
        return JsonResponse(
            {"success": False, "message": "Customer not found."}, status=404
        )
    except Exception as e:
        return JsonResponse(
            {"success": False, "message": f"Error: {str(e)}"}, status=500
        )


def customer_orders_ajax(request, customer_id):
    """
    AJAX endpoint to load customer orders tab content.
    Returns rendered HTML partial for the orders placed tab.

    Model method calls:
    - customer.get_orders() (from Customers)
    - customer.get_order_count() (from Customers)
    - customer.get_annual_orders_data() (from Customers)
    - customer.get_years_with_orders() (from Customers)
    """
    try:
        customer = get_object_or_404(Customers, customer_id=customer_id)
        customer_orders = customer.get_orders()
        order_count = customer.get_order_count()
        annual_orders = customer.get_annual_orders_data()
        years_with_orders = customer.get_years_with_orders()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Customers/_orders_placed.html",
            context={
                "customer": customer,
                "customer_orders": customer_orders,
                "order_count": order_count,
                "annual_orders": annual_orders,
                "years_with_orders": years_with_orders,
            },
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "message": f"Error loading orders: {str(e)}"}, status=500
        )


def customer_products_ajax(request, customer_id):
    """
    AJAX endpoint to load customer products tab content.
    Returns rendered HTML partial for the products purchased tab.

    Model method calls:
    - customer.get_ordered_products_with_quantity() (from Customers)
    - customer.get_product_category_data() (from Customers)
    - customer.get_categories_purchased() (from Customers)
    """
    try:
        customer = get_object_or_404(Customers, customer_id=customer_id)
        ordered_products = customer.get_ordered_products_with_quantity()
        category_data = customer.get_product_category_data()
        categories_purchased = customer.get_categories_purchased()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Customers/_products_purchased.html",
            context={
                "customer": customer,
                "ordered_products": ordered_products,
                "category_data": category_data,
                "categories_purchased": categories_purchased,
            },
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "message": f"Error loading products: {str(e)}"},
            status=500,
        )


def _generate_order_trend_chart(df):
    """
    Generate order trend chart showing individual orders and cumulative growth with trend analysis.
    Private helper function for customer_timeseries_ajax.

    Args:
        df: DataFrame with columns ['Date', 'OrderNum', 'Total']

    Returns:
        str: HTML div containing the Plotly chart
    """
    import plotly.graph_objects as go
    from plotly.offline import plot
    import numpy as np

    fig = go.Figure()

    # Add cumulative orders line first (base layer)
    fig.add_trace(
        go.Scatter(
            x=df["Date"],
            y=df["OrderNum"],
            mode="lines+markers",
            name="Cumulative Orders",
            line=dict(color="#0d6efd", width=3),
            marker=dict(size=8),
            hovertemplate="<b>%{x}</b><br>Total: %{y} orders<extra></extra>",
        )
    )

    # Add individual order markers on secondary axis
    order_counts = [1] * len(df)
    fig.add_trace(
        go.Scatter(
            x=df["Date"],
            y=order_counts,
            mode="markers",
            name="Individual Orders",
            marker=dict(size=10, color="#28a745", symbol="circle"),
            hovertemplate="<b>%{x}</b><br>Order placed<extra></extra>",
            yaxis="y2",
        )
    )

    # Calculate and add trend lines if enough data points
    if len(df) >= 3:
        x_numeric = np.arange(len(df))
        cumulative_values = df["OrderNum"].values

        # Fit polynomial trend (degree 2 for smooth curve)
        z_cumulative = np.polyfit(x_numeric, cumulative_values, min(2, len(df) - 1))
        p_cumulative = np.poly1d(z_cumulative)
        trend_cumulative = p_cumulative(x_numeric)

        # Calculate standard error for confidence bands
        residuals_cum = cumulative_values - trend_cumulative
        std_error_cum = np.std(residuals_cum)

        # Add confidence band (upper bound - invisible line)
        fig.add_trace(
            go.Scatter(
                x=df["Date"],
                y=trend_cumulative + std_error_cum,
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
                name="upper",
            )
        )

        # Add confidence band (lower bound with fill)
        fig.add_trace(
            go.Scatter(
                x=df["Date"],
                y=trend_cumulative - std_error_cum,
                mode="lines",
                line=dict(width=0),
                fillcolor="rgba(255, 165, 0, 0.2)",
                fill="tonexty",
                name="Trend Range",
                hoverinfo="skip",
            )
        )

        # Add trend line on top
        fig.add_trace(
            go.Scatter(
                x=df["Date"],
                y=trend_cumulative,
                mode="lines",
                name="Cumulative Trend",
                line=dict(color="#ff8c00", width=3, dash="dot"),
                hovertemplate="<b>Trend</b><br>%{y:.1f} orders<extra></extra>",
            )
        )

    fig.update_layout(
        title="Order Trends: Individual & Cumulative",
        xaxis_title="Date",
        yaxis_title="Cumulative Orders",
        yaxis2=dict(
            title="Order Placed",
            overlaying="y",
            side="right",
            showgrid=False,
            showticklabels=False,
        ),
        hovermode="x unified",
        height=300,
        margin=dict(l=20, r=20, t=40, b=20),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    return plot(fig, output_type="div")


def _generate_spending_chart(df):
    """
    Generate spending pattern chart with order values, average, and trend analysis.
    Private helper function for customer_timeseries_ajax.

    Args:
        df: DataFrame with columns ['Date', 'Total']

    Returns:
        str: HTML div containing the Plotly chart
    """
    import plotly.graph_objects as go
    from plotly.offline import plot
    import numpy as np

    avg_value = df["Total"].mean()
    fig = go.Figure()

    # Add actual order line with markers first (base layer)
    fig.add_trace(
        go.Scatter(
            x=df["Date"],
            y=df["Total"],
            mode="lines+markers+text",
            name="Order Total",
            line=dict(color="#198754", width=2),
            marker=dict(size=12, color="#198754", symbol="circle"),
            text=df["Total"].apply(lambda x: f"${x:.2f}"),
            textposition="top center",
            hovertemplate="<b>%{x}</b><br>Total: $%{y:,.2f}<extra></extra>",
        )
    )

    # Add average line
    fig.add_trace(
        go.Scatter(
            x=df["Date"],
            y=[avg_value] * len(df),
            mode="lines",
            name=f"Average: ${avg_value:.2f}",
            line=dict(color="#dc3545", width=2, dash="dash"),
            hovertemplate=f"<b>Average</b><br>${avg_value:,.2f}<extra></extra>",
        )
    )

    # Calculate and add trend line if enough data points
    if len(df) >= 3:
        x_numeric = np.arange(len(df))
        y_values = df["Total"].values

        # Fit polynomial (degree 2 for smooth curve)
        z = np.polyfit(x_numeric, y_values, min(2, len(df) - 1))
        p = np.poly1d(z)
        trend_y = p(x_numeric)

        # Calculate standard error for confidence bands
        residuals = y_values - trend_y
        std_error = np.std(residuals)

        # Add confidence band (upper bound - invisible line)
        fig.add_trace(
            go.Scatter(
                x=df["Date"],
                y=trend_y + std_error,
                mode="lines",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
                name="upper",
            )
        )

        # Add confidence band (lower bound with fill)
        fig.add_trace(
            go.Scatter(
                x=df["Date"],
                y=trend_y - std_error,
                mode="lines",
                line=dict(width=0),
                fillcolor="rgba(255, 165, 0, 0.2)",
                fill="tonexty",
                name="Trend Range",
                hoverinfo="skip",
            )
        )

        # Add trend line on top
        fig.add_trace(
            go.Scatter(
                x=df["Date"],
                y=trend_y,
                mode="lines",
                name="Spending Trend",
                line=dict(color="#ff8c00", width=3, dash="dot"),
                hovertemplate="<b>Trend</b><br>$%{y:,.2f}<extra></extra>",
            )
        )

    fig.update_layout(
        title="Order Value Over Time (with Trend Analysis)",
        xaxis_title="Date",
        yaxis_title="Order Total ($)",
        yaxis_tickprefix="$",
        yaxis_tickformat=",.2f",
        hovermode="x unified",
        height=300,
        margin=dict(l=20, r=20, t=40, b=20),
        plot_bgcolor="white",
        paper_bgcolor="white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    return plot(fig, output_type="div")


def customer_timeseries_ajax(request, customer_id):
    """
    AJAX endpoint to load customer time series analysis tab content.
    Returns rendered HTML partial with RFM metrics, order trends, and recency analysis.

    Model method calls:
    - customer.get_orders() (from Customers)
    - order.get_order_total() (from Orders)
    - order.get_order_details() (from Orders)
    """
    try:
        from django.utils import timezone
        from django.db.models import Count
        import pandas as pd
        import plotly.express as px
        import plotly.graph_objects as go
        from plotly.offline import plot

        customer = get_object_or_404(Customers, customer_id=customer_id)
        orders = customer.get_orders().order_by("order_date")

        if not orders.exists():
            # Customer has no orders
            time_series_data = {
                "recency": None,
                "frequency": 0,
                "monetary": 0.0,
                "avg_order_value": 0.0,
                "first_order_date": None,
                "last_order_date": None,
                "days_as_customer": 0,
                "avg_days_between_orders": None,
                "unique_categories": 0,
                "unique_products": 0,
                "total_items": 0,
                "avg_items_per_order": 0.0,
                "recent_orders": [],
                "order_trend_chart": None,
                "spending_chart": None,
            }
        else:
            # Calculate RFM metrics
            last_order = orders.last()
            first_order = orders.first()
            recency = (timezone.now().date() - last_order.order_date).days
            frequency = orders.count()
            monetary = sum(order.get_order_total() for order in orders)
            avg_order_value = monetary / frequency if frequency > 0 else 0

            # Calculate customer lifecycle metrics
            days_as_customer = (timezone.now().date() - first_order.order_date).days

            # Calculate average days between orders
            if frequency > 1:
                total_days = (last_order.order_date - first_order.order_date).days
                avg_days_between_orders = total_days / (frequency - 1)
            else:
                avg_days_between_orders = None

            # Get unique categories and products
            from .models import OrderDetails, Products

            order_ids = orders.values_list("order_id", flat=True)

            # Get unique products first
            unique_product_ids = (
                OrderDetails.objects.filter(order_id__in=order_ids)
                .values_list("product_id", flat=True)
                .distinct()
            )
            unique_products = len(list(unique_product_ids))

            # Get unique categories by fetching products and their categories
            unique_category_ids = set()
            for product_id in unique_product_ids:
                try:
                    product = Products.objects.get(product_id=product_id)
                    if product.category_id:
                        unique_category_ids.add(product.category_id)
                except Products.DoesNotExist:
                    pass
            unique_categories = len(unique_category_ids)

            # Calculate total items and average items per order
            total_items = sum(
                detail.quantity
                for order in orders
                for detail in order.get_order_details()
            )
            avg_items_per_order = total_items / frequency if frequency > 0 else 0

            # Get recent orders (last 5)
            recent_orders_list = []
            for order in orders.order_by("-order_date")[:5]:
                order_total = order.get_order_total()
                item_count = sum(
                    detail.quantity for detail in order.get_order_details()
                )
                days_ago = (timezone.now().date() - order.order_date).days
                recent_orders_list.append(
                    {
                        "order_id": order.order_id,
                        "order_date": order.order_date,
                        "days_ago": days_ago,
                        "total": order_total,
                        "item_count": item_count,
                    }
                )

            # Create order trend chart using Plotly
            order_trend_chart = None
            spending_chart = None
            if frequency >= 2:
                # Prepare data for charts
                import pandas as pd

                chart_data = []
                for order in orders:
                    chart_data.append(
                        {
                            "Date": order.order_date,
                            "Total": order.get_order_total(),
                            "OrderNum": len(chart_data) + 1,
                        }
                    )

                df = pd.DataFrame(chart_data)

                # Generate charts using private helper functions
                order_trend_chart = _generate_order_trend_chart(df)
                spending_chart = _generate_spending_chart(df)

            time_series_data = {
                "recency": recency,
                "frequency": frequency,
                "monetary": monetary,
                "avg_order_value": avg_order_value,
                "first_order_date": first_order.order_date,
                "last_order_date": last_order.order_date,
                "days_as_customer": days_as_customer,
                "avg_days_between_orders": avg_days_between_orders,
                "unique_categories": unique_categories,
                "unique_products": unique_products,
                "total_items": total_items,
                "avg_items_per_order": avg_items_per_order,
                "recent_orders": recent_orders_list,
                "order_trend_chart": order_trend_chart,
                "spending_chart": spending_chart,
            }

          # NEW: Loyalty / discount program status (based on current year)
        loyalty_status = customer.get_loyalty_status()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Customers/_time_series.html",
            context={"customer": customer, "time_series": time_series_data, "loyalty_status": loyalty_status},
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        import traceback

        traceback.print_exc()
        return JsonResponse(
            {"success": False, "message": f"Error loading time series: {str(e)}"},
            status=500,
        )


# endregion AJAX views for Customer tabs

# endregion Customer views

# region Employee views


class EmployeeDetailView(DetailView):
    """
    DetailView for displaying employee information with their orders, customers, and products sold.
    Shows comprehensive employee activity and performance data.
    """

    model = Employees
    template_name = "DjangoTradersApp/Employees/detail.html"
    context_object_name = "employee"
    pk_url_kwarg = "employee_id"

    def dispatch(self, request, *args, **kwargs):
        """
        Check if employee is logged in and viewing their own page.
        Employees can only view their own detail page.
        """
        employee_id = kwargs.get("employee_id")
        logged_in_employee_id = request.session.get("employee_id")

        # Require employee login
        if not logged_in_employee_id:
            messages.warning(request, "Please login to view employee information.")
            return redirect(f"{reverse('employee_login')}?next={request.path}")

        # Ensure they're viewing their own page
        if employee_id != logged_in_employee_id:
            messages.error(request, "You can only view your own employee information.")
            return redirect(
                "DjangoTraders.EmployeeDetail", employee_id=logged_in_employee_id
            )

        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Add employee orders, customers, and products to context."""
        context = super().get_context_data(**kwargs)
        context["employee_orders"] = self.object.get_orders()
        context["orders_count"] = self.object.get_orders_count()
        context["customers_served"] = self.object.get_customers_with_order_count()
        context["customers_count"] = self.object.get_customers_count()
        context["products_sold"] = self.object.get_products_with_stats()
        context["products_count"] = self.object.get_products_count()

        return context


# region Employee Authentication


def employee_login(request):
    """Handle employee login using last name as password (case-insensitive)"""
    # Redirect if already logged in
    if request.session.get("employee_id"):
        employee_id = request.session.get("employee_id")
        messages.info(request, "You are already logged in as an employee.")
        return redirect("DjangoTraders.EmployeeDetail", employee_id=employee_id)

    if request.method == "POST":
        form = EmployeeLoginForm(request.POST)
        if form.is_valid():
            employee = form.cleaned_data["employee"]
            password = form.cleaned_data["password"]

            # Check password (case-insensitive comparison with last name)
            if employee.last_name.lower() == password.lower():
                # Logout customer if logged in (mutual exclusive login)
                if request.session.get("customer_id"):
                    customer_name = request.session.get("customer_name", "Customer")
                    messages.info(
                        request,
                        f"{customer_name} has been logged out to allow employee login.",
                    )

                # Clear all session data first
                request.session.flush()

                # Store employee info in session
                request.session["employee_id"] = employee.employee_id
                request.session["employee_name"] = (
                    f"{employee.first_name} {employee.last_name}"
                )
                request.session["employee_title"] = employee.title or "Employee"

                messages.success(
                    request,
                    f"Welcome back, {employee.first_name} {employee.last_name}!",
                )

                # Redirect to next page or employee detail page
                next_url = request.GET.get(
                    "next",
                    reverse(
                        "DjangoTraders.EmployeeDetail",
                        kwargs={"employee_id": employee.employee_id},
                    ),
                )
                return redirect(next_url)
            else:
                messages.error(request, "Invalid password.")
    else:
        form = EmployeeLoginForm()

    return render(
        request,
        "DjangoTradersApp/Employees/login.html",
        {
            "form": form,
        },
    )


def employee_logout(request):
    """Handle employee logout"""
    # Get employee name before clearing session
    employee_name = request.session.get("employee_name", "Employee")

    # Clear all session data
    request.session.flush()

    # Show success message
    messages.success(
        request, f"Goodbye, {employee_name}! You have been logged out successfully."
    )

    # Redirect to home page
    return redirect("home")


# endregion Employee Authentication views

# region Employee AJAX views


def employee_summary_ajax(request, employee_id):
    """
    AJAX endpoint to load employee summary tab content.
    Returns rendered HTML partial for the employee summary tab.

    Model method calls:
    - employee.get_orders_count() (from Employees)
    - employee.get_customers_count() (from Employees)
    - employee.get_products_count() (from Employees)
    """
    try:
        employee = get_object_or_404(Employees, employee_id=employee_id)
        orders_count = employee.get_orders_count()
        customers_count = employee.get_customers_count()
        products_count = employee.get_products_count()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Employees/_employee_summary.html",
            context={
                "employee": employee,
                "orders_count": orders_count,
                "customers_count": customers_count,
                "products_count": products_count,
            },
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "error": f"Error loading summary: {str(e)}"},
            status=500,
        )


def employee_contact_ajax(request, employee_id):
    """
    AJAX endpoint to load employee contact info tab content.
    Returns rendered HTML partial for the contact information tab.
    """
    try:
        employee = get_object_or_404(Employees, employee_id=employee_id)

        html = render(
            request=request,
            template_name="DjangoTradersApp/Employees/_contact_info.html",
            context={"employee": employee},
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "error": f"Error loading contact info: {str(e)}"},
            status=500,
        )


def employee_orders_ajax(request, employee_id):
    """
    AJAX endpoint to load employee orders tab content.
    Returns rendered HTML partial for the orders placed tab.

    Model method calls:
    - employee.get_orders() (from Employees)
    - employee.get_orders_count() (from Employees)
    - employee.get_order_totals() (from Employees)
    """
    try:
        employee = get_object_or_404(Employees, employee_id=employee_id)
        employee_orders = employee.get_orders()
        orders_count = employee.get_orders_count()
        orders_total = employee.get_order_totals()

        # All these values are now pre-calculated in get_orders_total()
        employee_full_name = orders_total["employee_full_name"]
        company_total = orders_total["company_total"]
        employees_chart = orders_total["sales_chart"]

        html = render(
            request=request,
            template_name="DjangoTradersApp/Employees/_orders_placed.html",
            context={
                "employee": employee,
                "employee_orders": employee_orders,
                "orders_count": orders_count,
                "orders_total": orders_total,
                "employee_full_name": employee_full_name,
                "company_total": company_total,
                "employees_chart": employees_chart,
            },
        ).content.decode("utf-8")

        # When successful, the function returns a JSON response with two objects: "success" and "html"
        # success is a boolean indicating whether the operation was successful (True in this case)
        # html contains the rendered HTML content of the template as a string
        return JsonResponse({"success": True, "html": html})

    except Exception as e:
        return JsonResponse(
            {"success": False, "error": f"Error loading orders: {str(e)}"}, status=500
        )


def employee_customers_ajax(request, employee_id):
    """
    AJAX endpoint to load employee customers tab content.
    Returns rendered HTML partial for the customers served tab.

    Model method calls:
    - employee.get_customers_with_order_count() (from Employees)
    - employee.get_customers_count() (from Employees)
    """
    try:
        employee = get_object_or_404(Employees, employee_id=employee_id)
        customers_served = employee.get_customers_with_order_count()
        customers_count = employee.get_customers_count()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Employees/_customers_served.html",
            context={
                "employee": employee,
                "customers_served": customers_served,
                "customers_count": customers_count,
            },
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "error": f"Error loading customers: {str(e)}"},
            status=500,
        )


def employee_products_ajax(request, employee_id):
    """
    AJAX endpoint to load employee products tab content.
    Returns rendered HTML partial for the products sold tab.

    Model method calls:
    - employee.get_products_with_stats() (from Employees)
    - employee.get_products_count() (from Employees)
    """
    try:
        employee = get_object_or_404(Employees, employee_id=employee_id)
        products_sold = employee.get_products_with_stats()
        products_count = employee.get_products_count()

        html = render(
            request=request,
            template_name="DjangoTradersApp/Employees/_products_sold.html",
            context={
                "employee": employee,
                "products_sold": products_sold,
                "products_count": products_count,
            },
        ).content.decode("utf-8")

        return JsonResponse({"success": True, "html": html})
    except Exception as e:
        return JsonResponse(
            {"success": False, "error": f"Error loading products: {str(e)}"},
            status=500,
        )


# endregion Employee AJAX views

# endregion Employee views


# region Order views


class OrderDetailView(DetailView):
    """
    DetailView for displaying comprehensive order information with related data.

    Template Context:
        order: The primary Order object containing all order header information
            including dates, shipping details, customer reference, and totals

    Related Data Access:
        The Order model should provide methods or related managers to access:
        - Order line items with product details and quantities
        - Customer information for the order
        - Shipping and billing address details
        - Payment and fulfillment status information

    Use Cases:
        - Customer service representatives reviewing order details
        - Order fulfillment teams checking shipping requirements
        - Customers tracking their order status and contents
        - Management analyzing order patterns and customer behavior

    URL Integration:
        Expects a URL parameter named 'order_id' that corresponds to the
        order's primary key for object lookup and retrieval operations.
    """

    model = Orders
    template_name = "DjangoTradersApp/Orders/detail.html"
    context_object_name = "order"
    pk_url_kwarg = "order_id"


class OrderCreateView(CreateView):
    """CreateView for placing new orders with multiple line items."""

    model = Orders
    form_class = OrderForm
    template_name = "DjangoTradersApp/Orders/place_order.html"

    def dispatch(self, request, *args, **kwargs):
        """Load customer before processing the request.

        Uses customer_id from URL if provided, otherwise falls back to session.
        Stores customer_id in session for future use.
        Preserves employee_id in session if employee is logged in.
        """
        # Get customer_id from URL or session
        customer_id = kwargs.get("customer_id") or request.session.get("customer_id")

        if not customer_id:
            messages.error(
                request, "Please select a customer or log in to place an order."
            )
            return redirect("DjangoTraders.Customers")

        self.customer = get_object_or_404(Customers, pk=customer_id)

        # Store customer_id in session for future reference
        # Make sure we preserve employee_id if it exists
        employee_id = request.session.get("employee_id")
        request.session["customer_id"] = self.customer.customer_id
        if employee_id:
            # Re-store employee_id to ensure it's not lost
            request.session["employee_id"] = employee_id
        request.session.modified = True

        # Clear shopping cart mode flag when order page is accessed
        if request.session.get("shopping_cart_mode"):
            request.session["shopping_cart_mode"] = False
            request.session.modified = True

        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        """
        Set default values for the order form.
        You can set defaults here or in the form. Since the View is a container for the form, we are moving all defaults to the form itself.
        This keeps the logic centralized in the form and the view becomes a container for the form.
        """

        initial = super().get_initial()
        # today = timezone.now().date()
        # initial["order_date"] = today
        # initial["required_date"] = (timezone.now() + timezone.timedelta(days=14)).date()
        return initial

    def get_form_kwargs(self):
        """Pass customer and logged-in employee to the form.

        Always retrieves employee from session to maintain context.
        """
        kwargs = super().get_form_kwargs()
        kwargs["customer"] = self.customer

        # Always check session for logged-in employee
        employee_id = self.request.session.get("employee_id")
        if employee_id:
            try:
                employee = Employees.objects.get(employee_id=employee_id)
                kwargs["logged_in_employee"] = employee
                # Store employee_id in session for consistency
                self.request.session["employee_id"] = employee.employee_id
                self.request.session.modified = True
            except Employees.DoesNotExist:
                # Clear invalid employee_id from session
                self.request.session.pop("employee_id", None)
                self.request.session.modified = True

        return kwargs

    def get_context_data(self, **kwargs):
        """Add customer and line item formset to template context."""
        context = super().get_context_data(**kwargs)

        # Debug: Print session info
        print(f"DEBUG - Session data in get_context_data:")
        print(f"  employee_id: {self.request.session.get('employee_id')}")
        print(f"  employee_name: {self.request.session.get('employee_name')}")
        print(f"  customer_id: {self.request.session.get('customer_id')}")
        print(f"  customer_company: {self.request.session.get('customer_company')}")

        # Create formset with appropriate data
        if self.request.method == "POST":
            # On POST, use submitted data
            context["line_formset"] = OrderLineItemFormSet(
                self.request.POST, prefix="items"
            )
        else:
            # On GET, use cart data as initial
            cart_data = get_cart_items(self.request)
            initial_data = []

            for item in cart_data["items"]:
                product = item["product"]
                initial_data.append(
                    {
                        "product": product,
                        "quantity": item["quantity"],
                        "product_category": (
                            product.category.category_name if product.category else ""
                        ),
                        "product_unit_price": product.unit_price or 0,
                        "product_quantity_per_unit": product.quantity_per_unit or "",
                    }
                )

            context["line_formset"] = OrderLineItemFormSet(
                prefix="items", initial=initial_data if initial_data else [{}]
            )

        # Product data for JavaScript
        products = (
            Products.objects.filter(discontinued=0)
            .select_related("category")
            .order_by("product_name")
        )
        context["products_json"] = [
            {
                "id": product.product_id,
                "name": product.product_name,
                "category_name": (
                    product.category.category_name if product.category else ""
                ),
                "quantity_per_unit": product.quantity_per_unit or "",
                "unit_price": float(product.unit_price) if product.unit_price else 0,
            }
            for product in products
        ]

        # Customer address data for JavaScript
        context["customer"] = self.customer
        context["customer_address_json"] = {
            "company_name": self.customer.company_name or "",
            "address": self.customer.address or "",
            "city": self.customer.city or "",
            "region": self.customer.region or "",
            "postal_code": self.customer.postal_code or "",
            "country": self.customer.country or "",
        }

        return context

    def form_valid(self, form):
        """Handle valid form submission."""
        context = self.get_context_data()
        line_formset = context["line_formset"]

        if not line_formset.is_valid():
            messages.error(self.request, "Please correct the errors in order items.")
            return self.form_invalid(form)

        # Get valid line items - remove the ones marked for deletion using the "DELETE" flag.
        line_items = [
            data
            for data in line_formset.cleaned_data
            if data and not data.get("DELETE", False)
        ]

        if not line_items:
            messages.error(self.request, "Order must contain at least one item.")
            return self.form_invalid(form)

        # Create order and line items transactionally
        try:
            with transaction.atomic():
                order = form.save(commit=False)

                # Always use customer from session/dispatch
                order.customer = self.customer

                # Employee is already handled by form's clean_employee method
                # which returns the logged-in employee if the field was disabled
                # No need to override it here - trust the form's cleaned data

                # However, ensure employee is set if somehow missing
                if not order.employee_id:
                    employee_id = self.request.session.get("employee_id")
                    if employee_id:
                        order.employee_id = employee_id

                # order_date is now set by the form, not automatically
                # If for some reason it's not set, default to today
                if not order.order_date:
                    order.order_date = timezone.now().date()
                order.save()  # DB will auto-assign order_id

                # Create order details - use _id suffix for foreign key fields
                for item in line_items:
                    OrderDetails.objects.create(
                        order_id=order.order_id,  # Use order_id instead of order
                        product_id=item[
                            "product"
                        ].product_id,  # Use product_id instead of product
                        unit_price=item["product"].unit_price or 0,
                        quantity=item["quantity"],
                        discount=0,
                    )

                # Clear shopping cart after successful order
                clear_cart(self.request)

                messages.success(
                    self.request,
                    f"Order #{order.order_id} created successfully for {self.customer.company_name}!",
                )
                return redirect(self.get_success_url())

        except IntegrityError as exc:
            messages.error(
                self.request,
                f"Error creating order: Duplicate order ID. Please try again.",
            )
            return self.form_invalid(form)
        except Exception as exc:
            messages.error(self.request, f"Error creating order: {str(exc)}")
            return self.form_invalid(form)

    def form_invalid(self, form):
        """Handle invalid form submission - errors displayed inline in template."""
        return super().form_invalid(form)

    def get_success_url(self):
        """Redirect to customer detail page."""
        return reverse(
            "DjangoTraders.CustomerDetail",
            kwargs={"customer_id": self.customer.customer_id},
        )


def add_to_shopping_cart(request, product_id):
    """
    Add product to shopping cart and redirect appropriately.
    Customers can add multiple items before checking out.
    """
    # Check if user is logged in (customer or employee)
    customer_id = request.session.get("customer_id")
    employee_id = request.session.get("employee_id")

    # If no one is logged in, require login
    if not customer_id and not employee_id:
        messages.warning(request, "Please login to place an order.")
        return redirect(f"{reverse('customer_login')}?next={request.path}")

    # Get the product
    try:
        product = Products.objects.get(product_id=product_id)
    except Products.DoesNotExist:
        messages.error(request, "Product not found.")
        return redirect("DjangoTraders.Products")

    # Check if product is available
    if product.discontinued == 1:
        messages.error(
            request, f"{product.product_name} is discontinued and cannot be ordered."
        )
        return redirect("DjangoTraders.Products")

    # Check if 'checkout' parameter is present (user clicked from cart dropdown)
    checkout_now = request.GET.get("checkout", "false") == "true"

    # Add product to cart (don't clear - allow multiple items)
    cart = add_to_cart(request, product_id, quantity=1)
    cart_items = get_cart_items(request)

    # Show success message
    if cart_items["count"] == 1:
        messages.success(
            request,
            f"{product.product_name} has been added to your cart.",
        )
    else:
        messages.success(
            request,
            f"{product.product_name} has been added to your cart. You now have {cart_items['count']} items.",
        )

    # If customer is logged in and checkout is requested, go to order page
    if customer_id and checkout_now:
        return redirect("DjangoTraders.OrderCreate", customer_id=customer_id)

    # If customer is logged in but not checking out yet, stay on products page
    if customer_id:
        return redirect("DjangoTraders.Products")

    # If employee is logged in, they need to select a customer
    # Set a flag in session to indicate shopping cart mode
    request.session["shopping_cart_mode"] = True
    request.session.modified = True

    messages.info(
        request,
        f"Product added to cart ({cart_items['count']} items). Now select a customer to complete the order.",
    )
    return redirect("DjangoTraders.Customers")


# endregion Order views

# region Products views
# Products views - Class-based views


class ProductListView(ListView):
    """
    ListView for products with search and filtering capabilities.

    Supports filtering by product name, category, supplier, price range,
    and availability status. Provides dropdown data for form elements.

    Search Features:
        - Product name: Partial text matching for flexible product discovery
        - Category filtering: Exact category matching with dropdown selection
        - Supplier filtering: Exact supplier matching for vendor-specific searches
        - Price range: Minimum and maximum price boundaries for budget filtering
        - Availability: Option to show only available (non-discontinued) products

    """

    model = Products
    template_name = "DjangoTradersApp/Products/Index.html"
    context_object_name = "products"

    def get_queryset(self):
        """Filter products by name, category, supplier, price range, and availability."""
        queryset = super().get_queryset()

        product_search = self.request.GET.get("product")
        if product_search:
            queryset = queryset.filter(product_name__icontains=product_search)

        category_search = self.request.GET.get("category")
        if category_search:
            queryset = queryset.filter(category__category_name__iexact=category_search)

        supplier_search = self.request.GET.get("supplier")
        if supplier_search:
            queryset = queryset.filter(supplier__company_name__iexact=supplier_search)

        min_price = self.request.GET.get("min_price")
        if min_price:
            queryset = queryset.filter(unit_price__gte=float(min_price))

        max_price = self.request.GET.get("max_price")
        if max_price:
            queryset = queryset.filter(unit_price__lte=float(max_price))

        available_only = self.request.GET.get("available_only")
        if available_only:
            queryset = queryset.filter(discontinued=0)

        return queryset

    def get_context_data(self, **kwargs):
        """Add search form persistence data and dropdown options to context."""
        context = super().get_context_data(**kwargs)
        context["search_product"] = self.request.GET.get("product", "")
        context["search_category"] = self.request.GET.get("category", "")
        context["search_supplier"] = self.request.GET.get("supplier", "")
        context["search_min_price"] = self.request.GET.get("min_price", "")
        context["search_max_price"] = self.request.GET.get("max_price", "")
        context["search_available_only"] = self.request.GET.get("available_only", "")

        context["available_categories"] = self.model.get_all_categories()
        context["available_suppliers"] = self.model.get_all_suppliers()
        context["price_min"] = self.model.get_min_price()
        context["price_max"] = self.model.get_max_price()

        return context


class ProductDetailView(DetailView):
    """
    DetailView for displaying comprehensive product information.
    """

    from .models import Products

    model = Products
    template_name = "DjangoTradersApp/Products/Detail.html"
    context_object_name = "product"
    pk_url_kwarg = "product_id"

    def get_context_data(self, **kwargs):

        context = super().get_context_data(**kwargs)

        """Add related orders and order count to product detail context."""
        try:
            context["product_orders"] = self.object.get_orders()
            context["order_count"] = self.object.get_order_count()
        except AttributeError:
            pass

        return context


# endregion Products views

# region Supplier views

"""
Function-based views are simpler and more explicit.
They are useful for simple views that do not require the full functionality of class-based views,
or for non-standard views (Anything out side of CRUDL views).

This view is designed to handle AJAX requests to fetch supplier details
and return them in a format suitable for modal display.
Hence the choice of function-based view over class-based view.
"""


def supplier_detail_modal(request, supplier_id):
    """
    AJAX view to return supplier details for modal display.

    Returns JSON containing rendered HTML content for modal insertion.
    Uses partial template specifically designed for modal content.
    """
    supplier = get_object_or_404(Suppliers, supplier_id=supplier_id)

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        # AJAX request - return JSON response for modal
        html = render(
            request=request,
            template_name="DjangoTradersApp/Suppliers/_supplier_detail.html",
            context={"supplier": supplier},
        ).content.decode("utf-8")

        return JsonResponse({"html": html})

    return JsonResponse({"error": "Invalid request"}, status=400)


def customer_data_analysis_demo(request, customer_id):
    """Small synchronous demo view for classroom use.

    Shows automated data analysis summary and supports rule-based chat
    using pattern matching and statistical analysis.
    """
    customer = get_object_or_404(Customers, customer_id=customer_id)
    analysis_response = None
    user_query = ""
    if request.method == "POST":
        user_query = request.POST.get("analysis_query", "").strip()
        if user_query:
            # Use rule-based customer chat
            analysis_response = data_analysis.customer_chat(customer, user_query)

    # Also include pre-computed summaries so the page shows something on GET
    try:
        cat_info = customer.get_product_category_data() or {}
        cat_df = pd.DataFrame(cat_info.get("category_data", []))
    except Exception:
        cat_df = pd.DataFrame()

    try:
        prod_info = customer.get_product_data() or {}
        prod_df = pd.DataFrame(prod_info.get("product_data", []))
    except Exception:
        prod_df = pd.DataFrame()

    cat_summary = data_analysis.summarize_categories_df(cat_df)
    prod_summary = data_analysis.summarize_products_df(prod_df)

    return render(
        request,
        "DjangoTradersApp/Customers/data_analysis_demo.html",
        {
            "customer": customer,
            "analysis_response": analysis_response,
            "category_summary": cat_summary,
            "product_summary": prod_summary,
            "user_query": user_query,
        },
    )


# endregion Customer views

# region Market Basket Analysis views


def market_basket_analysis(request):
    """
    Market Basket Analysis view showing product associations.

    Displays association rules discovered from order transactions,
    showing which products are frequently purchased together.

    Optimized with lower default thresholds for sparse data.
    """
    from .ml import market_basket

    # Get parameters from request with optimized defaults
    min_support = float(request.GET.get("min_support", 0.005))  # 0.5% (lowered from 1%)
    min_confidence = float(
        request.GET.get("min_confidence", 0.2)
    )  # 20% (lowered from 30%)
    top_n = int(request.GET.get("top_n", 20))

    # Run market basket analysis
    results = market_basket.run_market_basket_analysis(
        min_support=min_support, min_confidence=min_confidence, top_n=top_n
    )

    # Get statistics
    stats = market_basket.get_statistics_summary()

    return render(
        request,
        "DjangoTradersApp/MarketBasket/analysis.html",
        {"results": results, "stats": stats, "title": "Market Basket Analysis"},
    )


# endregion Market Basket Analysis views


# region Customer Segmentation views


def customer_segmentation(request):
    """
    Customer Segmentation view showing RFM-based clusters.

    Displays customer segments discovered using K-Means clustering
    on RFM (Recency, Frequency, Monetary) features.
    """
    from .ml import segmentation

    # Get parameters from request
    n_clusters = int(request.GET.get("n_clusters", 4))

    # Run segmentation
    results = segmentation.run_customer_segmentation(n_clusters=n_clusters)

    return render(
        request,
        "DjangoTradersApp/Segmentation/analysis.html",
        {"results": results, "title": "Customer Segmentation"},
    )


# endregion Customer Segmentation views


# region Product Recommendations views


def product_recommendations_view(request, customer_id):
    """
    Product recommendations for a specific customer.

    Shows personalized product recommendations using hybrid
    collaborative and content-based filtering.
    """
    from .ml import recommendations
    from .models import Customers, Products

    # Get the customer object
    try:
        customer = Customers.objects.get(customer_id=customer_id)
    except Customers.DoesNotExist:
        return render(
            request,
            "DjangoTradersApp/Recommendations/customer.html",
            {
                "customer": None,
                "results": {
                    "success": False,
                    "error": f"Customer {customer_id} not found",
                },
                "title": "Customer Recommendations",
            },
        )

    # Get parameters
    method = request.GET.get("method", "hybrid")
    top_n = int(request.GET.get("top_n", 10))

    # Get recommendations from ML module
    ml_results = recommendations.get_product_recommendations(
        customer_id=customer_id, method=method, top_n=top_n
    )

    # If ML results failed, return error
    if not ml_results.get("success"):
        return render(
            request,
            "DjangoTradersApp/Recommendations/customer.html",
            {
                "customer": customer,
                "results": ml_results,
                "title": f"Recommendations for {customer.company_name}",
            },
        )

    # Enhance recommendations with full Product objects
    enhanced_recommendations = []
    for rec in ml_results.get("recommendations", []):
        try:
            product = Products.objects.get(product_id=rec["product_id"])
            enhanced_recommendations.append(
                {
                    "product": product,
                    "score": rec["score"],
                    "method": rec.get("method", ""),
                }
            )
        except Products.DoesNotExist:
            continue

    # Get customer statistics
    customer_summary = customer.get_customer_summary()

    # Get favorite category from category data
    favorite_category = "N/A"
    category_data = customer.get_product_category_data()
    if category_data and category_data.get("category_data"):
        # Find the category with the highest spending
        categories = category_data["category_data"]
        if categories:
            top_category = max(categories, key=lambda x: x["Amount"])
            favorite_category = top_category["Category"]

    customer_stats = {
        "total_orders": customer_summary.get("total_orders", 0),
        "unique_products": customer_summary.get("unique_products", 0),
        "total_spent": customer_summary.get("total_spent", 0),
        "favorite_category": favorite_category,
    }

    # Build results dictionary for template
    results = {
        "success": True,
        "method": method,
        "top_n": top_n,
        "recommendations": enhanced_recommendations,
        "customer_stats": customer_stats,
    }

    return render(
        request,
        "DjangoTradersApp/Recommendations/customer.html",
        {
            "customer": customer,
            "results": results,
            "title": f"Recommendations for {customer.company_name}",
        },
    )


def similar_products_view(request, product_id):
    """
    Show products similar to a given product.
    """
    from .ml import recommendations

    top_n = int(request.GET.get("top_n", 5))

    # Ensure product_id is int
    product_id = int(product_id)

    # Get similar products
    similar_list = recommendations.get_similar_products(product_id, top_n)

    from .models import Products

    try:
        product = Products.objects.get(product_id=product_id)
    except Products.DoesNotExist:
        product = None
        return render(
            request,
            "DjangoTradersApp/Recommendations/similar.html",
            {
                "product": None,
                "results": {
                    "success": False,
                    "error": f"Product with ID {product_id} not found.",
                },
                "title": "Similar Products",
            },
        )

    # Format results to match template expectations
    similar_products = []
    for item in similar_list:
        try:
            # Ensure product_id is int (may come as numpy type from pandas operations)
            product_id = int(item["product_id"])
            sim_product = Products.objects.get(product_id=product_id)

            # Calculate price difference
            price_diff = None
            if product.unit_price and sim_product.unit_price:
                price_diff = abs(product.unit_price - sim_product.unit_price)

            similar_products.append(
                {
                    "product": sim_product,
                    "product_id": product_id,  # Pass the int directly for template URLs
                    "score": item["score"],
                    "same_category": sim_product.category_id == product.category_id,
                    "same_supplier": sim_product.supplier_id == product.supplier_id,
                    "price_diff": price_diff,  # Price difference for tooltips
                    "frequently_bought_together": False,  # Could enhance this with market basket data
                }
            )
        except (Products.DoesNotExist, ValueError, TypeError):
            continue

    results = {"success": True, "similar_products": similar_products, "top_n": top_n}

    return render(
        request,
        "DjangoTradersApp/Recommendations/similar.html",
        {
            "product": product,
            "product_id": product_id,  # Pass int directly for template URLs
            "results": results,
            "title": f"Similar Products",
        },
    )


# endregion Product Recommendations views

# endregion Supplier views
