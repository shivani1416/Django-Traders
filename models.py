# Standard library imports
import base64
from datetime import datetime
from io import BytesIO

# Third-party imports
import matplotlib

# Data manipulation and visualization imports
import pandas as pd

matplotlib.use("Agg")  # Use non-interactive backend for server-side rendering
import matplotlib.pyplot as plt
import plotly.express as px
import seaborn as sns
from plotly.offline import plot

# Django imports
from django.db import models
from django.db.models import Count, Max, Min, Sum
from django.db.models.functions import ExtractYear
# Django import for extra credit requirement 2
from django.utils import timezone


class Customers(models.Model):

    # region Customer Fields from Database.
    customer_id = models.CharField(primary_key=True, max_length=5)
    company_name = models.CharField(max_length=40)
    contact_name = models.CharField(max_length=30, blank=True, null=True)
    contact_title = models.CharField(max_length=30, blank=True, null=True)
    address = models.CharField(max_length=60, blank=True, null=True)
    city = models.CharField(max_length=15, blank=True, null=True)
    region = models.CharField(max_length=15, blank=True, null=True)
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    country = models.CharField(max_length=15, blank=True, null=True)
    phone = models.CharField(max_length=24, blank=True, null=True)
    fax = models.CharField(max_length=24, blank=True, null=True)
    Password = models.CharField(max_length=64, blank=True, null=True, default="pass")

    class Meta:
        managed = False
        db_table = "customers"
        ordering = ["company_name"]

    # endregion

    # region Class Methods
    """
    Class methods apply to the class as a whole, rather than to
    individual instances of the class.
    They are defined using the @classmethod decorator and take cls as
    the first parameter, which refers to the class itself.
    """

    @classmethod
    def get_all_countries(cls):
        """
        Returns a list of all unique countries from the customer records.
        All the countries in this list will be from the current records.

        classmethod: A Member method - a method that is bound to the class and not the instance.
        cls: The class itself. The data type is <class 'DjangoTradersApp.models.Customers'>

        """
        countries = (
            cls.objects.values_list("country", flat=True)
            .distinct()
            .order_by("-country")
        )
        return countries

    # endregion Class Methods

    # region Model Methods
    def __str__(self):
        """
        String representation of the Customer object.
        An f-string is a string formatting method .
        It allows embedding expressions directly inside strings
        using the f prefix and placing variables or expressions
        inside curly braces {}.

        This __str__ function
        returns the company and contact names using the f-string:
        """
        return f"Company: {self.company_name} [Contact: {self.contact_name}]"

    def get_full_address(self):
        """
        Returns the full address of the customer by concatenating
        the address, city, region, postal code, and country.
        """
        return f"{self.address}, {self.city}, {self.region}, {self.postal_code}, {self.country}"

    def get_order_count(self):
        """
        Returns the number of orders associated with this customer.
        Uses the related_name 'orders' defined in the Orders model.
        If no orders exist, it returns 0.
        """
        return self.orders.count()

    def get_orders(self):
        """
        Returns a queryset of all orders associated with this customer,
        ordered by date and ID (most recent first).
        """
        return self.orders.all().order_by("-order_date", "-order_id")

    def get_ordered_products(self):
        """
        Returns a queryset of all products ordered by this customer.
        Since we're using property-based relationships for OrderDetails,
        we need to manually traverse the relationships.

        Cross-class dependencies:
        - Calls self.get_orders() (from Customers)
        - Queries OrderDetails.objects to get product IDs
        - Queries Products.objects to get product objects
            Added select_related so supplier/category can be accessed in templates
        without extra queries.
        """
        # Use get_orders() for consistency instead of direct access
        order_ids = self.get_orders().values_list("order_id", flat=True)
        product_ids = OrderDetails.objects.filter(order_id__in=order_ids).values_list(
            "product_id", flat=True
        )

        return (
        Products.objects.filter(product_id__in=product_ids)
        .select_related("supplier", "category")
        .distinct()
        )

    def get_ordered_products_with_quantity(self):
        """
        Returns a list of products ordered by this customer
        with total quantity purchased, sorted by quantity (highest first).

        Cross-class dependencies:
        - Calls self.get_orders() (from Customers)
        - Calls self.get_ordered_products() (from Customers)
        - Queries OrderDetails.objects to aggregate quantities
        """

        # Use get_orders() for consistency instead of direct access
        order_ids = self.get_orders().values_list("order_id", flat=True)

        products_data = []
        for product in self.get_ordered_products():
            total_quantity = (
                OrderDetails.objects.filter(
                    order_id__in=order_ids, product_id=product.product_id
                ).aggregate(Sum("quantity"))["quantity__sum"]
                or 0
            )

            products_data.append({"product": product, "total_quantity": total_quantity})

        # Sort by total_quantity descending - no lambda needed!
        return sorted(products_data, key=lambda x: x["total_quantity"], reverse=True)

    def set_password(self, raw_password):
        """
        Password methods for plain text (DEVELOPMENT ONLY - NOT SECURE!)
        For secure passwords, Django uses hashing algorithms
        such as Argon2 or SHA256.
        Store password as plain text (NOT SECURE - for development only)
        """
        self.Password = raw_password

    def check_password(self, raw_password):
        """
        Check if the provided password matches the stored
        plain text password
        """
        return self.Password == raw_password if self.Password else False

    # endregion Model Methods

    # region Data Visualization Methods

    def get_annual_orders_data(self):
        """Return annual order data as a dictionary"""
        orders = self.get_orders()
        if not orders:
            return None

        order_data = []
        for order in orders:
            if order.order_date:
                order_data.append(
                    {"Year": order.order_date.year, "OrderTotal": order.order_total}
                )

        if not order_data:
            return None

        # Aggregate and return clean data
        df = pd.DataFrame(order_data)
        annuals = df.groupby("Year")["OrderTotal"].sum().reset_index()

        return {
            "annual_data": annuals.to_dict("records"),
            "grand_total": annuals["OrderTotal"].sum(),
            "plot_html": self._generate_annual_plot(annuals),  # Keep chart generation
        }

    def _generate_annual_plot(self, annual_orders_data):
        """Private method to generate annual orders chart using Plotly"""
        annual_orders_data["Year"] = annual_orders_data["Year"].astype(str)
        fig = px.bar(
            annual_orders_data, x="Year", y="OrderTotal", color="Year", text_auto=True
        )

        fig.update_layout(
            title="Annual Orders",
            xaxis_title="Year",
            yaxis_title="Total",
            plot_bgcolor="white",
            paper_bgcolor="white",
            showlegend=False,
            yaxis_tickprefix="$",
            yaxis_tickformat=",.2f",
            height=300,  # Fixed height for compact display
            margin=dict(l=50, r=50, t=50, b=50),  # Compact margins
        )
        return plot(fig, output_type="div")

    def get_years_with_orders(self):
        """Return a list of years when the customer placed orders."""
        years = (
            self.orders.filter(order_date__isnull=False)
            .annotate(year=ExtractYear("order_date"))
            .values_list("year", flat=True)
            .distinct()
            .order_by("year")
        )
        return list(years)

    def get_monthly_orders_data(self, year):
        """Return monthly order data for a specific year"""
        orders = self.get_orders()
        if not orders:
            return None

        order_data = []
        for order in orders:
            if order.order_date and order.order_date.year == year:
                order_data.append(
                    {"Month": order.order_date.month, "OrderTotal": order.order_total}
                )

        if not order_data:
            return None

        # Aggregate by month
        df = pd.DataFrame(order_data)
        monthly = df.groupby("Month")["OrderTotal"].sum().reset_index()

        # Create month names
        month_names = [
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "May",
            "Jun",
            "Jul",
            "Aug",
            "Sep",
            "Oct",
            "Nov",
            "Dec",
        ]
        monthly["MonthName"] = monthly["Month"].apply(lambda x: month_names[x - 1])

        return {
            "monthly_data": monthly.to_dict("records"),
            "year_total": monthly["OrderTotal"].sum(),
            "plot_html": self._generate_monthly_plot(monthly, year),
        }

    def _generate_monthly_plot(self, monthly_orders_data, year):
        """Private method to generate monthly orders chart using Plotly"""
        fig = px.bar(
            monthly_orders_data,
            x="MonthName",
            y="OrderTotal",
            color="MonthName",
            text_auto=True,
        )
        fig.update_layout(
            title=f"Monthly Orders - {year}",
            xaxis_title="Month",
            yaxis_title="Total",
            plot_bgcolor="white",
            paper_bgcolor="white",
            showlegend=False,
            yaxis_tickprefix="$",
            yaxis_tickformat=",.2f",
            height=300,
            margin=dict(l=50, r=50, t=50, b=50),
        )
        return plot(fig, output_type="div")

    def get_product_category_data(self):
        """
        Return product purchase data grouped by category.

        Cross-class dependencies:
        - Calls self.get_orders() (from Customers)
        - Queries OrderDetails.objects for order line items
        - Accesses detail.product (Products via OrderDetails property)
        - Accesses product.category (Categories via Products ForeignKey)
        - Calls self._generate_category_plot() (from Customers)
        - Calls self._generate_category_donut() (from Customers)
        """
        # Get all orders for this customer
        orders = self.get_orders()
        if not orders:
            return None

        # Get order IDs
        order_ids = list(orders.values_list("order_id", flat=True))

        # Get all order details for these orders
        order_details = OrderDetails.objects.filter(order_id__in=order_ids)

        if not order_details:
            return None

        # Build data for each order detail
        category_data = []
        for detail in order_details:
            product = detail.product
            if product and product.category:
                category_data.append(
                    {
                        "Category": product.category.category_name,
                        "Amount": detail.line_total,
                    }
                )

        if not category_data:
            return None

        # Aggregate by category
        df = pd.DataFrame(category_data)
        categories = df.groupby("Category")["Amount"].sum().reset_index()
        categories = categories.sort_values("Category", ascending=True)

        return {
            "category_data": categories.to_dict("records"),
            "total_spent": categories["Amount"].sum(),
            "plot_html": self._generate_category_plot(categories),
            "donut_html": self._generate_category_donut(categories),
        }

    def get_product_data(self):
        """
        Return product purchase data with individual product details.

        Cross-class dependencies:
        - Calls self.get_orders() (from Customers)
        - Queries OrderDetails.objects for order line items
        - Accesses detail.product (Products via OrderDetails property)
        - Accesses product.category (Categories via Products ForeignKey)
        """
        # Get all orders for this customer
        orders = self.get_orders()
        if not orders:
            return None

        # Get order IDs
        order_ids = list(orders.values_list("order_id", flat=True))

        # Get all order details for these orders
        order_details = OrderDetails.objects.filter(order_id__in=order_ids)

        if not order_details:
            return None

        # Build data for each order detail
        product_data = []
        for detail in order_details:
            product = detail.product
            if product:
                product_data.append(
                    {
                        "Product": product.product_name,
                        "ProductID": product.product_id,
                        "Category": (
                            product.category.category_name
                            if product.category
                            else "Unknown"
                        ),
                        "Quantity": detail.quantity,
                        "UnitPrice": detail.unit_price,
                        "Amount": detail.line_total,
                    }
                )

        if not product_data:
            return None

        # Aggregate by product
        df = pd.DataFrame(product_data)
        products = (
            df.groupby(["Product", "ProductID", "Category"])
            .agg({"Quantity": "sum", "Amount": "sum"})
            .reset_index()
        )
        products = products.sort_values("Amount", ascending=False)

        return {
            "product_data": products.to_dict("records"),
            "total_spent": products["Amount"].sum(),
            "total_quantity": products["Quantity"].sum(),
        }

    def _generate_category_plot(self, spending_by_categories):
        """Private method to generate product category chart using Seaborn"""
        # Create figure and axis
        fig, ax = plt.subplots(figsize=(10, 6.5))

        # Set seaborn style
        sns.set_style("whitegrid")

        # Create bar plot
        bars = sns.barplot(
            data=spending_by_categories,
            x="Category",
            y="Amount",
            hue="Category",
            palette="Set2",
            ax=ax,
            legend=False,
        )

        # Customize the plot
        ax.set_title(
            "Spending by Product Category", fontsize=14, fontweight="bold", pad=20
        )
        ax.set_xlabel("Category", fontsize=12)
        ax.set_ylabel("Total Spent", fontsize=12)

        # Format y-axis as currency
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"${x:,.2f}"))

        # Add value labels on top of bars
        for container in bars.containers:
            bars.bar_label(container, fmt="$%.2f", padding=3)

        # Rotate x-axis labels if needed
        plt.xticks(rotation=45, ha="right")

        # Adjust layout to prevent label cutoff
        plt.tight_layout()

        # Convert plot to base64 encoded image
        buffer = BytesIO()
        plt.savefig(buffer, format="png", dpi=100, bbox_inches="tight")
        buffer.seek(0)
        image_png = buffer.getvalue()
        buffer.close()
        plt.close(fig)

        # Encode to base64
        graphic = base64.b64encode(image_png).decode("utf-8")

        # Return as HTML img tag
        return f'<img src="data:image/png;base64,{graphic}" class="img-fluid" alt="Category Spending Chart"/>'

    def _generate_category_donut(self, spending_by_categories):
        """Private method to generate category distribution donut chart"""
        # Create figure with more width to accommodate legend
        fig, ax = plt.subplots(figsize=(21, 18))

        # Prepare data
        categories = spending_by_categories["Category"].tolist()
        amounts = spending_by_categories["Amount"].tolist()
        total = sum(amounts)

        # Define colors - using a pleasant palette
        colors = sns.color_palette("Set2", len(categories))

        # Create a function to format the autopct labels
        def make_autopct(values):
            def my_autopct(pct):
                val = pct * total / 100.0
                return f"${val:,.0f}\n({pct:.1f}%)"

            return my_autopct

        # Create donut chart (pie chart with a white circle in center)
        # Display labels outside the chart using labeldistance
        # Use Pandas to build custom labels: "Category: $Amount (Percent%)"
        spending_by_categories = spending_by_categories.copy()
        spending_by_categories["Percent"] = (
            spending_by_categories["Amount"] / total * 100
        )
        spending_by_categories["Label"] = spending_by_categories.apply(
            lambda row: f"{row['Category']}: ${row['Amount']:,.2f} ({row['Percent']:.1f}%)",
            axis=1,
        )
        custom_labels = spending_by_categories["Label"].tolist()

        wedges, texts = ax.pie(
            amounts,
            labels=custom_labels,  # Show category, amount, percent
            autopct=None,  # No autopct, info is in label
            startangle=90,
            colors=colors,
            wedgeprops=dict(width=0.5, edgecolor="white", linewidth=2),
            textprops={"fontsize": 18},  # Smaller font size
            labeldistance=1.35,  # Push labels further outside
        )
        # No autotexts to style when autopct=None

        # Add title
        ax.set_title("Category Distribution", fontsize=32, fontweight="bold", pad=20)

        # Equal aspect ratio ensures that pie is drawn as a circle
        ax.axis("equal")

        # Create legend labels with category, amount, and percentage
        legend_labels = []
        for i, (category, amount) in enumerate(zip(categories, amounts)):
            percentage = (amount / total) * 100
            legend_labels.append(f"{category}: ${amount:,.2f} ({percentage:.1f}%)")

        # Add legend with custom labels
        ax.legend(
            wedges,
            legend_labels,
            title="Categories",
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1),
            fontsize=22,
            title_fontsize=28,
            frameon=True,
            fancybox=False,
            shadow=True,
        )

        # Adjust layout to prevent legend cutoff
        plt.tight_layout()

        # Convert plot to base64 encoded image
        buffer = BytesIO()
        plt.savefig(buffer, format="png", dpi=100, bbox_inches="tight")
        buffer.seek(0)
        image_png = buffer.getvalue()
        buffer.close()
        plt.close(fig)

        # Encode to base64
        graphic = base64.b64encode(image_png).decode("utf-8")

        # Return as HTML img tag
        return f'<img src="data:image/png;base64,{graphic}" class="img-fluid" alt="Category Distribution Donut Chart"/>'

    def get_categories_purchased(self):
        """
        Return list of unique categories the customer has purchased from.

        Cross-class dependencies:
        - Calls self.get_ordered_products() (from Customers)
        - Accesses product.category (Categories via Products ForeignKey)
        """
        products = self.get_ordered_products()
        categories = set()
        for product in products:
            if product.category:
                categories.add(product.category.category_name)
        return sorted(list(categories))

    def get_monthly_category_data(self, category_name):
        """
        Return monthly spending data for a specific category.

        Cross-class dependencies:
        - Calls self.get_orders() (from Customers)
        - Queries OrderDetails.objects for order line items
        - Accesses detail.product (Products via OrderDetails property)
        - Accesses detail.order (Orders via OrderDetails property)
        - Accesses product.category (Categories via Products ForeignKey)
        - Calls self._generate_monthly_category_plot() (from Customers)
        """
        orders = self.get_orders()
        if not orders:
            return None

        order_ids = list(orders.values_list("order_id", flat=True))
        order_details = OrderDetails.objects.filter(order_id__in=order_ids)

        # Build data with month information
        monthly_data = []
        for detail in order_details:
            product = detail.product
            order = detail.order
            if (
                product
                and product.category
                and product.category.category_name == category_name
                and order.order_date
            ):
                monthly_data.append(
                    {
                        "Month": order.order_date.month,
                        "Year": order.order_date.year,
                        "Amount": detail.line_total,
                    }
                )

        if not monthly_data:
            return None

        # Aggregate by month (across all years)
        df = pd.DataFrame(monthly_data)
        monthly = df.groupby("Month")["Amount"].sum().reset_index()

        # Create month names
        month_names = [
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "May",
            "Jun",
            "Jul",
            "Aug",
            "Sep",
            "Oct",
            "Nov",
            "Dec",
        ]
        monthly["MonthName"] = monthly["Month"].apply(lambda x: month_names[x - 1])

        return {
            "monthly_data": monthly.to_dict("records"),
            "category_total": monthly["Amount"].sum(),
            "plot_html": self._generate_monthly_category_plot(monthly, category_name),
        }

    def _generate_monthly_category_plot(
        self, monthly_spending_in_category, category_name
    ):
        """Private method to generate monthly category spending chart using Seaborn"""
        # Create figure and axis
        fig, ax = plt.subplots(figsize=(10, 5.5))

        # Set seaborn style
        sns.set_style("whitegrid")

        # Create bar plot
        bars = sns.barplot(
            data=monthly_spending_in_category,
            x="MonthName",
            y="Amount",
            hue="MonthName",
            palette="husl",
            ax=ax,
            legend=False,
        )

        # Customize the plot
        ax.set_title(
            f"Monthly Spending - {category_name}",
            fontsize=14,
            fontweight="bold",
            pad=20,
        )
        ax.set_xlabel("Month", fontsize=12)
        ax.set_ylabel("Total Spent", fontsize=12)

        # Format y-axis as currency
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f"${x:,.2f}"))

        # Add value labels on top of bars
        for container in bars.containers:
            bars.bar_label(container, fmt="$%.2f", padding=3)

        # Rotate x-axis labels if needed
        plt.xticks(rotation=45, ha="right")

        # Adjust layout
        plt.tight_layout()

        # Convert plot to base64 encoded image
        buffer = BytesIO()
        plt.savefig(buffer, format="png", dpi=100, bbox_inches="tight")
        buffer.seek(0)
        image_png = buffer.getvalue()
        buffer.close()
        plt.close(fig)

        # Encode to base64
        graphic = base64.b64encode(image_png).decode("utf-8")

        # Return as HTML img tag
        return f'<img src="data:image/png;base64,{graphic}" class="img-fluid" alt="Monthly Category Spending Chart"/>'

    # endregion Data Visualization Methods

    # region Customer Summary Metrics

    def get_customer_summary(self):
        """
        Get comprehensive summary statistics for customer.
        Returns dict with all key metrics.
        """
        # Use existing method to get order count
        total_orders = self.get_order_count()

        if total_orders == 0:
            return {
                "total_orders": 0,
                "total_spent": 0,
                "average_order_value": 0,
                "first_order_date": None,
                "last_order_date": None,
                "days_as_customer": 0,
                "days_since_last_order": None,
                "unique_products": 0,
                "customer_segment": "New",
            }

        # Get orders for calculating totals
        orders = self.get_orders()

        # Calculate total spent using the order_total property
        total_spent = sum(order.order_total for order in orders)
        average_order_value = total_spent / total_orders if total_orders > 0 else 0

        # Get date aggregations
        date_stats = orders.aggregate(
            first_order=Min("order_date"),
            last_order=Max("order_date"),
        )

        first_order_date = date_stats["first_order"]
        last_order_date = date_stats["last_order"]

        # Days as customer
        if first_order_date:
            days_as_customer = (datetime.now().date() - first_order_date).days
        else:
            days_as_customer = 0

        # Days since last order
        if last_order_date:
            days_since_last_order = (datetime.now().date() - last_order_date).days
        else:
            days_since_last_order = None

        # Unique products purchased
        unique_products = self.get_ordered_products().count()

        # Calculate customer segment
        customer_segment = self._calculate_customer_segment(
            total_orders, total_spent, days_since_last_order
        )

        return {
            "total_orders": total_orders,
            "total_spent": total_spent,
            "average_order_value": average_order_value,
            "first_order_date": first_order_date,
            "last_order_date": last_order_date,
            "days_as_customer": days_as_customer,
            "days_since_last_order": days_since_last_order,
            "unique_products": unique_products,
            "customer_segment": customer_segment,
        }
    # function added for extra credit requirement 2
    def get_loyalty_status(self):
        """
        Loyalty / discount program based on current YEAR spend.

        Levels:
            - Gold      : 2.5% discount for >= $5,000 per year
            - Diamond   : 5.0% discount for >= $7,500 per year
            - Platinum  : 7.5% discount for >= $10,000 per year

        Uses the customer's spending in the current calendar year and
        derives guidance using monthly averages.
        """
        today = timezone.now().date()
        current_year = today.year

        # All orders for the current year
        yearly_orders = self.get_orders().filter(order_date__year=current_year)

        # If no orders this year, return a "Starter" baseline
        if not yearly_orders.exists():
            return {
                "year": current_year,
                "year_total": 0.0,
                "avg_monthly": 0.0,
                "projected_year_total": 0.0,
                "current_level": "Starter",
                "current_discount": 0.0,
                "next_level": "Gold",
                "next_level_min": 5000.0,
                "amount_to_next_level": 5000.0,
                "monthly_needed_for_next": None,
            }

        # Total spent this year (uses your order_total property)
        year_total = sum(o.order_total for o in yearly_orders)

        # Months elapsed in the current year (1–12)
        months_elapsed = today.month
        avg_monthly = year_total / months_elapsed if months_elapsed > 0 else 0.0

        # Simple projection for the full year based on current pace
        projected_year_total = avg_monthly * 12

        # Define tiers (min spend for the year)
        tiers = [
            {"name": "Gold", "min": 5000.0, "discount": 2.5},
            {"name": "Diamond", "min": 7500.0, "discount": 5.0},
            {"name": "Platinum", "min": 10000.0, "discount": 7.5},
        ]

        # Determine current level
        current_level = "Starter"
        current_discount = 0.0
        for tier in tiers:
            if year_total >= tier["min"]:
                current_level = tier["name"]
                current_discount = tier["discount"]

        # Determine next level (first tier above current total)
        next_level = None
        next_level_min = None
        for tier in tiers:
            if year_total < tier["min"]:
                next_level = tier["name"]
                next_level_min = tier["min"]
                break

        amount_to_next_level = None
        monthly_needed_for_next = None

        if next_level and next_level_min is not None:
            amount_to_next_level = max(0.0, next_level_min - year_total)

            remaining_months = 12 - months_elapsed
            if remaining_months > 0:
                monthly_needed_for_next = amount_to_next_level / remaining_months
            else:
                # End of year – treat as one lump amount
                monthly_needed_for_next = amount_to_next_level

        return {
            "year": current_year,
            "year_total": year_total,
            "avg_monthly": avg_monthly,
            "projected_year_total": projected_year_total,
            "current_level": current_level,
            "current_discount": current_discount,
            "next_level": next_level,
            "next_level_min": next_level_min,
            "amount_to_next_level": amount_to_next_level,
            "monthly_needed_for_next": monthly_needed_for_next,
        }

    def _calculate_customer_segment(self, total_orders, total_spent, days_since_last):
        """
        Calculate customer segment based on RFM-like logic.
        Returns: VIP, Loyal, Regular, At-Risk, or Dormant
        """
        if total_orders == 0:
            return "New"

        # VIP: High spending (>$5000) and recent activity
        if (
            total_spent
            and total_spent > 5000
            and (days_since_last is None or days_since_last < 90)
        ):
            return "VIP"

        # Loyal: Many orders and recent activity
        if total_orders >= 10 and (days_since_last is None or days_since_last < 90):
            return "Loyal"

        # At-Risk: Good history but haven't ordered recently
        if (
            (total_orders >= 5 or (total_spent and total_spent > 2000))
            and days_since_last
            and days_since_last > 90
        ):
            return "At-Risk"

        # Dormant: No recent activity
        if days_since_last and days_since_last > 180:
            return "Dormant"

        # Regular: Default for active customers
        return "Regular"

    def get_top_products(self, limit=5):
        """
        Get top N products by quantity purchased.
        Returns list of dicts with product and quantity.
        """
        products_with_qty = self.get_ordered_products_with_quantity()
        return products_with_qty[:limit]

    # endregion Customer Summary Metrics


class Employees(models.Model):
    """
    Need the Employees model here as Order uses Employees to denote the employee that placed the order.
    So we MUST have this model appear before orders to avoid error in the definition of Orders below.
    """

    # region Employee Fields from Database.
    employee_id = models.SmallIntegerField(primary_key=True)
    last_name = models.CharField(max_length=20)
    first_name = models.CharField(max_length=10)
    title = models.CharField(max_length=30, blank=True, null=True)
    title_of_courtesy = models.CharField(max_length=25, blank=True, null=True)
    birth_date = models.DateField(blank=True, null=True)
    hire_date = models.DateField(blank=True, null=True)
    address = models.CharField(max_length=60, blank=True, null=True)
    city = models.CharField(max_length=15, blank=True, null=True)
    region = models.CharField(max_length=15, blank=True, null=True)
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    country = models.CharField(max_length=15, blank=True, null=True)
    home_phone = models.CharField(max_length=24, blank=True, null=True)
    extension = models.CharField(max_length=4, blank=True, null=True)
    photo = models.BinaryField(blank=True, null=True)
    notes = models.TextField(blank=True, null=True)
    reports_to = models.ForeignKey(
        "self", models.DO_NOTHING, db_column="reports_to", blank=True, null=True
    )
    photo_path = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "employees"

    # endregion

    def __str__(self):
        """String representation showing employee name and title."""
        return f"{self.first_name} {self.last_name} - {self.title or 'Employee'}"

    def get_orders(self):
        """
        Get all orders handled by this employee.
        Returns a QuerySet of every order for the employee, sorted by most recent order date.

        Cross-class dependencies:
        - Queries Orders.objects filtered by this employee
        """
        return Orders.objects.filter(employee=self).order_by("-order_date")

    def get_orders_count(self):
        """
        Get total number of orders handled by this employee.
        Returns an integer count of orders.
        """
        return self.get_orders().count()

    def get_customers(self):
        """
        Get all unique customers this employee has served.
        Returns a QuerySet of unique customers sorted by company name.

        Cross-class dependencies:
        - Queries Customers.objects via reverse relationship through Orders
        """
        return (
            Customers.objects.filter(orders__employee=self)
            .distinct()
            .order_by("company_name")
        )

    def get_customers_count(self):
        """Get total number of unique customers served."""
        return self.get_customers().count()

    def get_products_sold(self):
        """
        Get all unique products sold by this employee.

        Cross-class dependencies:
        - Queries Orders.objects filtered by this employee
        - Queries OrderDetails.objects for order line items
        - Queries Products.objects to get product information
        """
        # Since OrderDetails doesn't have ForeignKey, we need to use a subquery

        # Get all order IDs for this employee
        order_ids = Orders.objects.filter(employee=self).values_list(
            "order_id", flat=True
        )

        # Get all Distinct product IDs from order details for those orders
        product_ids = (
            OrderDetails.objects.filter(order_id__in=order_ids)
            .values_list("product_id", flat=True)
            .distinct()
        )

        # Get the actual Product objects
        return Products.objects.filter(product_id__in=product_ids).order_by(
            "product_name"
        )

    def get_products_count(self):
        """Get total number of unique products sold."""
        return self.get_products_sold().count()

    def get_products_with_stats(self):
        """
        Get products with total quantity sold and number of orders.

        Cross-class dependencies:
        - Calls self.get_orders() (from Employees)
        - Calls self.get_products_sold() (from Employees)
        - Queries OrderDetails.objects for aggregated statistics
        """
        order_ids = self.get_orders().values_list("order_id", flat=True)

        products_data = []
        for product in self.get_products_sold():
            # Use aggregate for efficient DB calculation
            stats = OrderDetails.objects.filter(
                order_id__in=order_ids, product_id=product.product_id
            ).aggregate(
                total_quantity=Sum("quantity"),
                order_count=Count("order_id", distinct=True),
            )

            products_data.append(
                {
                    "product": product,
                    "total_quantity": stats["total_quantity"] or 0,
                    "order_count": stats["order_count"] or 0,
                }
            )

        return products_data

    def get_customers_with_order_count(self):
        """
        Get customers with order count - optimized with single query.
        Returns a list of dicts with 'customer' and 'order_count' keys.

        Cross-class dependencies:
        - Calls self.get_customers() (from Employees)
        - Queries Orders.objects to count orders per customer
        """

        customers_data = []
        for customer in self.get_customers():
            # Use annotate to get count in the same query
            order_count = (
                Orders.objects.filter(
                    employee=self, customer=customer
                )  # Filter orders for this employee and customer
                .values("customer")  # the .values() function will group by customer
                .annotate(
                    count=Count("order_id")
                )  # Count orders per customer and annotate as 'count' in the result
                .order_by(
                    "customer"
                )  # Order by customer for consistency and since the data is grouped by customer
                .first()  # get the first (and only) result for this customer
            )
            count = (
                order_count["count"] if order_count else 0
            )  # Extract count or default to 0 - it is called "count" because of the annotate above
            customers_data.append(
                {"customer": customer, "order_count": count}
            )  # for that customer, add to the list the customer object and the order count

        # now the loop has ended and the customers_data list has the customer objects and their number of orders they placed with this employee
        # we return that list - called customers_data
        return customers_data

    # def get_customers_with_total_spend(self):
    #     """
    #     Get customers with total amount spent.
    #     Returns a list of dicts with 'customer' and 'total_spent' keys.
    #     Re-use functions as much as possible.

    #     Cross-class dependencies:
    #     - Calls self.get_customers() (from Employees)
    #     - Calls self.get_orders() (from Employees)
    #     - Calls order.get_order_total() (from Orders) for each order
    #     """
    #     customers_data = []  # Initialize empty list to hold customer data
    #     for (
    #         customer
    #     ) in (
    #         self.get_customers()
    #     ):  # Loop through each unique customer served by this employee
    #         # Get all orders for this employee and customer
    #         orders = self.get_orders().filter(customer=customer)

    #         # Sum up the order totals using the Order model's get_order_total() method
    #         total_spent = sum(order.get_order_total() for order in orders)

    #         customers_data.append({"customer": customer, "total_spent": total_spent})

    #     return customers_data

    # Used for the Orders Tab on Employees.
    def get_order_totals(self):
        """
        Get total amount of all orders handled by this employee.
        Returns a dictionary containing:
        - employee_total: This employee's total sales
        - employee_rank: This employee's rank based on total sales (1 = highest)
        - employee_full_name: Full name of the employee
        - all_employees: Dictionary with each employee's name and their total sales
        - company_total: Total sales across all employees
        - sales_chart: HTML string containing Plotly bar chart of all employees' sales

        Cross-class dependencies:
        - Calls self.get_orders() (from Employees)
        - Calls order.get_order_total() (from Orders) for each order
        - Queries Employees.objects.all() to get all employees
        - Calls emp.get_orders() (from Employees) for each employee
        - Calls self._generate_employees_revenues_chart() (from Employees)
        """
        # Calculate employee's total by summing all their order totals
        employee_orders = self.get_orders()
        employee_total = (
            sum(order.get_order_total() for order in employee_orders)
            if employee_orders
            else 0
        )

        # Calculate totals for all employees
        all_employees_data = {}
        for emp in Employees.objects.all():
            emp_orders = emp.get_orders()
            emp_total = (
                sum(order.get_order_total() for order in emp_orders)
                if emp_orders
                else 0
            )
            emp_name = f"{emp.first_name} {emp.last_name}"
            all_employees_data[emp_name] = emp_total

        # Calculate company total
        company_total = sum(all_employees_data.values())

        # Calculate rank - sort employees by total sales (descending) and find current employee's rank
        sorted_employees = sorted(
            all_employees_data.items(), key=lambda x: x[1], reverse=True
        )
        current_employee_name = f"{self.first_name} {self.last_name}"

        # Find current employee's rank by looping through sorted list
        # Rank is 1-based (1st place = rank 1), so we add 1 to the index
        employee_rank = None
        for idx, (name, sales_total) in enumerate(sorted_employees):
            if name == current_employee_name:
                employee_rank = idx + 1  # Convert 0-based index to 1-based rank
                break  # Stop searching once we find the employee

        # Generate sales chart
        sales_chart = self._generate_order_totals_chart(
            all_employees_data, current_employee_name
        )

        return {
            "employee_total": employee_total,
            "employee_rank": employee_rank,
            "employee_full_name": current_employee_name,
            "total_employees": Employees.objects.count(),
            "all_employees": all_employees_data,
            "company_total": company_total,
            "sales_chart": sales_chart,
        }

    def _generate_order_totals_chart(self, all_employees_data, current_employee_name):
        """
        Private method to generate the Plotly bar chart using Plotly Express.

        Args:
            all_employees_data: Dictionary with employee names as keys and total sales as values
            current_employee_name: Full name of the current employee to highlight

        Returns:
            HTML string containing the Plotly chart
        """
        # Sort employees by total sales (descending)
        sorted_employees = sorted(
            all_employees_data.items(), key=lambda x: x[1], reverse=True
        )

        # Create DataFrame for px.bar
        df = pd.DataFrame(sorted_employees, columns=["Employee", "Total Sales"])

        # Create colors - highlight current employee
        df["Color"] = df["Employee"].apply(
            lambda x: (
                "Current Employee" if x == current_employee_name else "Other Employees"
            )
        )

        # Create bar chart using Plotly Express
        fig = px.bar(
            df,
            x="Employee",
            y="Total Sales",
            color="Color",
            color_discrete_map={
                "Current Employee": "#0d6efd",
                "Other Employees": "#6c757d",
            },
            title="Total Sales by Employee",
            labels={"Total Sales": "Total Sales ($)"},
            text="Total Sales",
        )

        # Format text labels as currency
        fig.update_traces(texttemplate="$%{text:,.2f}", textposition="outside")

        # Update layout for modal display
        fig.update_layout(
            template="plotly_white",
            height=400,
            margin=dict(t=40, b=80, l=40, r=40),  # Compact margins
            showlegend=True,
            legend=dict(
                title="",
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1,
            ),
            autosize=True,  # Allow responsive sizing
        )

        # Convert to HTML div with responsive config
        return plot(
            fig,
            output_type="div",
            config={
                "responsive": True,
                "displayModeBar": False,
            },  # Responsive and hide mode bar
        )


class OrderDetails(models.Model):
    """
            Edits/Additions:
    Model:
        1. Added a method to calculate the line total with discount.
        2. Removed ForeignKey relationships and replaced with properties to fetch related objects.
        3. Added comments to explain the use of @property decorator.
        4. Removed CompositePrimaryKey as Django does not support it natively.

    Functions:
        1. order: Property to get the related Order object.
        2. product: Property to get the related Product object.
        3. line_total: Property to calculate the line total after applying discount.

    """

    # region OrderDetails Fields from Database.

    # Note: Removed ForeignKey relationships to Orders and Products.
    # Use only the actual database columns that exist and added properties to fetch related objects instead.
    order_id = models.IntegerField(primary_key=True)
    product_id = models.IntegerField()
    unit_price = models.FloatField()
    quantity = models.SmallIntegerField()
    discount = models.FloatField()

    class Meta:
        managed = False
        db_table = "order_details"

    # endregion

    # Add properties to get related objects
    @property
    def order(self):
        """
        The "@property" decorator is used, instead of a method, to allow access to the object.

        By adding the "@property", you can access it like an attribute, without needing to call it like a method.
        By accessing it as an attribute, you can write cleaner and more intuitive code.
        Most importantly, a property behaves like an attribute, but works like a method
        by executing code inside the property/method when accessed.

        Moreover, the property is stored in memory like an attribute,
        while  method is handled as methods that are called from the dictionary of the parent object.

        Bottom line  - we dont need to call it like a method with parentheses - we can just use "order_details_instance.order"
        to get the Order object related to the OrderDetails instance.

        Cross-class dependencies:
        - Queries Orders.objects to get the related order
        """
        return Orders.objects.get(order_id=self.order_id)

    @property
    def product(self):
        """
        As with the above, this works just like a method, but is accessed like an attribute.
        Used to get the Product object related to this OrderDetails instance.

        Cross-class dependencies:
        - Queries Products.objects to get the related product
        """
        return Products.objects.get(product_id=self.product_id)

    @property
    def line_total(self):
        """
        Calculate the line total after applying discount
        Line Total = (Unit Price * Quantity) - Discount
        Returns the line total as a float.
        """
        gross_total = self.unit_price * self.quantity
        discount_total = gross_total * (self.discount / 100)
        return gross_total - discount_total


class Orders(models.Model):
    """
    Edits/Additions:
    1.  Added related_name="orders" in "customer" to create a reverse relationship from Customers to Orders.
    This allows  every Customer to get their orders using customer.orders.all() and order.customer gets the customer for an order.

    2. Added a method get_order_details to fetch all order details for this order.
        This method returns a  List (queryset) of OrderDetails objects related to this order.

    3. Added a method get_order_total to calculate the total amount for this order.
        This method uses the "sum" function to add up all values of line_total  from the related OrderDetails.
        It returns the total as a float.

    4. Added a property "order_total" to provide easier access to the order total in templates.
        This property does not do anything, it simply asks for the value of get_order_total and returns it.
                This way, in templates, we can use {{ order.order_total }} instead of calling a method.
    """

    # region Order Fields from Database.
    # AutoField denotes an auto-incrementing primary key.
    order_id = models.AutoField(primary_key=True)

    customer = models.ForeignKey(
        Customers,
        on_delete=models.CASCADE,
        db_column="customer_id",
        related_name="orders",
    )

    employee = models.ForeignKey(
        Employees,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="employee_id",
    )
    order_date = models.DateField(blank=True, null=True)
    required_date = models.DateField(blank=True, null=True)
    shipped_date = models.DateField(blank=True, null=True)
    ship_via = models.ForeignKey(
        "Shippers",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column="ship_via",
    )
    freight = models.DecimalField(
        max_digits=10, decimal_places=2, blank=True, null=True
    )
    ship_name = models.CharField(max_length=40, blank=True, null=True)
    ship_address = models.CharField(max_length=60, blank=True, null=True)
    ship_city = models.CharField(max_length=15, blank=True, null=True)
    ship_region = models.CharField(max_length=15, blank=True, null=True)
    ship_postal_code = models.CharField(max_length=10, blank=True, null=True)
    ship_country = models.CharField(max_length=15, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "orders"
        ordering = ["-order_id"]

    # endregion Order Fields from Database.

    def __str__(self):
        return f"Order #{self.order_id} - {self.customer.company_name}"

    # Added Methods
    def get_order_details(self):
        """
        Get all order details for this order.
        Returns a list of OrderDetails objects.

        Cross-class dependencies:
        - Queries OrderDetails.objects filtered by this order's ID
        """
        return OrderDetails.objects.filter(order_id=self.order_id)

    def get_order_total(self):
        """
        Calculate the total amount for this order by summing all line_total values
        from the related OrderDetails.
        Returns the total as a float.

        Cross-class dependencies:
        - Calls self.get_order_details() (from Orders)
        - Accesses detail.line_total property (from OrderDetails)
        """
        order_details = self.get_order_details()
        total = sum(detail.line_total for detail in order_details)
        return total

    @property
    def order_total(self):
        """
        Property version of get_order_total for easier template access.
        """
        return self.get_order_total()


class Categories(models.Model):
    category_id = models.SmallIntegerField(primary_key=True)
    category_name = models.CharField(max_length=15)
    description = models.TextField(blank=True, null=True)
    picture = models.BinaryField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = "categories"

    def __str__(self):
        return f"{self.category_name}"


class Products(models.Model):
    # region Products Fields from Database.
    product_id = models.SmallIntegerField(primary_key=True)
    product_name = models.CharField(max_length=40)
    supplier = models.ForeignKey(
        "Suppliers", models.DO_NOTHING, blank=True, null=True, related_name="products"
    )
    category = models.ForeignKey(Categories, models.DO_NOTHING, blank=True, null=True)
    quantity_per_unit = models.CharField(max_length=20, blank=True, null=True)
    unit_price = models.FloatField(blank=True, null=True)
    units_in_stock = models.SmallIntegerField(blank=True, null=True)
    units_on_order = models.SmallIntegerField(blank=True, null=True)
    reorder_level = models.SmallIntegerField(blank=True, null=True)
    discontinued = models.IntegerField()

    class Meta:
        managed = False
        db_table = "products"

    # endregion Products Fields from Database.

    def __str__(self):
        return f"{self.product_name}"

    @classmethod
    def get_all_categories(cls):
        """
        Returns a list of all unique category names from the products that have categories.
        Since category is a ForeignKey to Categories model, we access the category_name
        through the relationship.
        """
        categories = (
            cls.objects.filter(
                category__isnull=False
            )  # Only products that have a category
            .values_list("category__category_name", flat=True)
            .distinct()
            .order_by("category__category_name")
        )
        return categories

    @classmethod
    def get_all_suppliers(cls):
        """
        Returns a list of all unique supplier names from the products that have suppliers.
        Since supplier is a ForeignKey to Suppliers model, we access the company_name
        through the relationship.
        """
        suppliers = (
            cls.objects.filter(
                supplier__isnull=False
            )  # Only products that have a supplier
            .values_list("supplier__company_name", flat=True)
            .distinct()
            .order_by("supplier__company_name")
        )
        return suppliers

    @classmethod
    def get_max_price(cls):
        """
        Returns the maximum price of all products.
        """
        return cls.objects.aggregate(models.Max("unit_price"))["unit_price__max"]

    @classmethod
    def get_min_price(cls):
        """
        Returns the minimum price of all products.
        """
        return cls.objects.aggregate(models.Min("unit_price"))["unit_price__min"]


class Region(models.Model):
    region_id = models.SmallIntegerField(primary_key=True)
    region_description = models.CharField(max_length=60)

    class Meta:
        managed = False
        db_table = "region"


class Shippers(models.Model):
    shipper_id = models.SmallIntegerField(primary_key=True)
    company_name = models.CharField(max_length=40)
    phone = models.CharField(max_length=24, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "shippers"

    def __str__(self):
        """String representation showing shipper name."""
        return f"{self.company_name}"


class Suppliers(models.Model):
    # region Supplier Fields from Database.
    supplier_id = models.SmallIntegerField(primary_key=True)
    company_name = models.CharField(max_length=40)
    contact_name = models.CharField(max_length=30, blank=True, null=True)
    contact_title = models.CharField(max_length=30, blank=True, null=True)
    address = models.CharField(max_length=60, blank=True, null=True)
    city = models.CharField(max_length=15, blank=True, null=True)
    region = models.CharField(max_length=15, blank=True, null=True)
    postal_code = models.CharField(max_length=10, blank=True, null=True)
    country = models.CharField(max_length=15, blank=True, null=True)
    phone = models.CharField(max_length=24, blank=True, null=True)
    fax = models.CharField(max_length=24, blank=True, null=True)
    homepage = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = "suppliers"

    # endregion Supplier Fields from Database.

    @property
    def supplier_products(self):
        # Use the related_name 'products' from Products model ForeignKey to Suppliers
        return self.products.all()

    @property
    def supplier_address(self):
        """
        Returns the full address of the supplier by concatenating
        the address, city, region, postal code, and country.
        """
        return f"{self.address}, {self.city}, {self.region}, {self.postal_code}, {self.country}"
