import random, string, time

from django import forms
from django.forms import formset_factory

from .models import Customers, Employees, Orders, Products, Shippers
from datetime import date, datetime, timedelta


class CustomerForm(forms.ModelForm):
    """ModelForm for creating and editing Customer records."""

    class Meta:
        model = Customers
        fields = [
            "customer_id",
            "company_name",
            "contact_name",
            "contact_title",
            "address",
            "city",
            "region",
            "postal_code",
            "country",
            "phone",
            "fax",
        ]
        widgets = {
            field: forms.TextInput(attrs={"class": "form-control"})
            for field in fields
            if field != "customer_id"
        }
        widgets["customer_id"] = forms.TextInput(
            attrs={"class": "form-control-plaintext", "readonly": True}
        )

    def __init__(self, *args, **kwargs):
        """Initialize form with appropriate customer_id styling."""
        super().__init__(*args, **kwargs)

        # Set required fields
        self.fields["company_name"].required = True
        self.fields["contact_name"].required = True
        self.fields["country"].required = True

        # Configure customer_id field
        if self.instance.pk:
            self.fields["customer_id"].help_text = "Customer ID cannot be changed"
        else:
            self.fields["customer_id"].widget.attrs.update(
                {
                    "style": "background-color: #f8f9fa; font-weight: bold;",
                    "placeholder": "Auto-generated",
                }
            )
            self.fields["customer_id"].help_text = (
                "Auto-generated random 5-character ID"
            )

        self.fields["customer_id"].required = False

    def clean_company_name(self):
        """Validate company name."""
        company_name = self.cleaned_data.get("company_name", "").strip()
        if len(company_name) < 2:
            raise forms.ValidationError(
                "Company name must be at least 2 characters long."
            )
        return company_name

    def clean_contact_name(self):
        """Validate contact name."""
        contact_name = self.cleaned_data.get("contact_name", "").strip()
        if len(contact_name) < 2:
            raise forms.ValidationError(
                "Contact name must be at least 2 characters long."
            )
        if any(char.isdigit() for char in contact_name):
            raise forms.ValidationError("Contact name cannot contain numbers.")
        return contact_name

    def clean_customer_id(self):
        """Return existing or generate new customer_id."""
        if self.instance.pk:
            return self.instance.customer_id
        return self._generate_unique_customer_id()

    def _generate_unique_customer_id(self):
        """Generate a unique customer ID."""
        for _ in range(1000):
            customer_id = "".join(random.choices(string.ascii_uppercase, k=5))
            if not Customers.objects.filter(customer_id=customer_id).exists():
                return customer_id

        # Fallback using timestamp
        timestamp = str(int(time.time()))[-5:]
        return f"C{timestamp}"[:5].upper()


class OrderForm(forms.ModelForm):
    """
    The OrderForm instance handles details about the order including shipping information for the customer and the employee assigned to the order.
    """

    # The checkbox for using customer address is not part of the Orders model,
    # So, it cannot be part of the Meta fields.
    # We can define it here or directly in the template.
    use_customer_address = forms.BooleanField(
        required=False,
        initial=True,
        label="Use customer address for shipping",
        # The widget translates to the HTML input element. You add classes, id, etc. here, just like you would in the html template.
        widget=forms.CheckboxInput(
            attrs={"class": "w3-check", "id": "useCustomerAddress"}
        ),
    )

    class Meta:
        model = Orders
        # Specify the fields that will be included in the form
        fields = [
            "employee",
            "order_date",
            "required_date",
            "ship_via",
            "ship_name",
            "ship_address",
            "ship_city",
            "ship_region",
            "ship_postal_code",
            "ship_country",
        ]

        # for each field, specify the widget (the html input element) to be used and any attributes.
        # the class decides the styling of the input element and required makes the field mandatory.
        # widgets control the visual representation of the form fields, not the values.
        widgets = {
            "employee": forms.Select(
                attrs={
                    "class": "form-select",
                    "required": True,
                }
            ),
            "order_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "form-control",
                    "required": True,
                    "min": date.today().isoformat(),
                    "value": date.today().isoformat(),
                }
            ),
            "required_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "form-control",
                    "required": True,
                }
            ),
            "ship_via": forms.Select(
                attrs={
                    "class": "form-select",
                    "required": True,
                }
            ),
            "ship_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Recipient Name",
                    "required": True,
                }
            ),
            "ship_address": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Street Address",
                    "required": True,
                }
            ),
            "ship_city": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "City",
                    "required": True,
                }
            ),
            "ship_region": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "State/Region",
                }
            ),
            "ship_postal_code": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Postal Code",
                    "required": True,
                }
            ),
            "ship_country": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Country",
                    "required": True,
                }
            ),
        }
        # Custom labels for better readability
        labels = {
            "employee": "Assigned Employee",
            "order_date": "Order Date",
            "required_date": "Required Delivery Date",
            "ship_via": "Shipping Method",
            "ship_name": "Ship To Name",
            "ship_address": "Shipping Address",
            "ship_city": "City",
            "ship_region": "State/Region",
            "ship_postal_code": "Postal Code",
            "ship_country": "Country",
        }

    def __init__(self, *args, **kwargs):
        """
        The init method creates the form instance.
        Here, we specify the initial data and validation for the form fields.
        Each field is associated with a queryset that defines its initial data, empty label, and required status.
        """
        # Extract customer from kwargs if provided
        self.customer = kwargs.pop("customer", None)
        # Extract logged-in employee from kwargs if provided
        self.logged_in_employee = kwargs.pop("logged_in_employee", None)
        super().__init__(*args, **kwargs)

        # For each field, set up the queryset, empty label, and required status.
        # For example, the employee field is populated with all employees ordered by last and first name.
        # Set up employee field
        self.fields["employee"].queryset = Employees.objects.all().order_by(
            "last_name", "first_name"
        )
        self.fields["employee"].empty_label = (
            "-- Select an Employee --"  # Default empty label when no selection is made.
        )
        self.fields["employee"].required = True

        # If an employee is logged in, pre-select them and make field readonly
        if self.logged_in_employee and not self.is_bound:
            self.fields["employee"].initial = self.logged_in_employee
            # Make the field readonly by disabling it
            self.fields["employee"].widget.attrs["disabled"] = True
            self.fields["employee"].help_text = (
                f"Logged in as: {self.logged_in_employee.first_name} {self.logged_in_employee.last_name}"
            )

        # The queryset for the shipping method is populated with all shippers ordered by company name.
        self.fields["ship_via"].queryset = Shippers.objects.all().order_by(
            "company_name"
        )
        self.fields["ship_via"].empty_label = "-- Select Shipping Method --"
        self.fields["ship_via"].required = True

        # Set date field defaults
        self.fields["order_date"].initial = date.today()
        self.fields["required_date"].initial = date.today() + timedelta(days=21)

        # Make other required fields explicit
        self.fields["order_date"].required = True
        self.fields["required_date"].required = True
        self.fields["ship_via"].required = True
        self.fields["ship_name"].required = True
        self.fields["ship_address"].required = True
        self.fields["ship_city"].required = True
        self.fields["ship_postal_code"].required = True
        self.fields["ship_country"].required = True

        # Pre-populate shipping fields with customer address if customer is provided
        # and this is a new form (not bound with POST data)
        if self.customer and not self.is_bound:
            # Use customer's contact name as default ship_name
            if self.customer.contact_name:
                self.fields["ship_name"].initial = self.customer.contact_name
            elif self.customer.company_name:
                self.fields["ship_name"].initial = self.customer.company_name

            # Pre-populate address fields
            self.fields["ship_address"].initial = self.customer.address or ""
            self.fields["ship_city"].initial = self.customer.city or ""
            self.fields["ship_region"].initial = self.customer.region or ""
            self.fields["ship_postal_code"].initial = self.customer.postal_code or ""
            self.fields["ship_country"].initial = self.customer.country or ""

    def clean_employee(self):
        """Validate that an employee is selected."""
        employee = self.cleaned_data.get("employee")
        # If employee field was disabled (logged-in employee), restore it
        if not employee and self.logged_in_employee:
            employee = self.logged_in_employee
        if not employee:
            raise forms.ValidationError("An employee must be assigned to the order.")
        return employee

    def clean_order_date(self):
        """Validate that order date is not in the past."""
        order_date = self.cleaned_data.get("order_date")
        if order_date and order_date < date.today():
            raise forms.ValidationError("Order date cannot be in the past.")
        return order_date

    def clean_ship_via(self):
        """Validate that a shipping method is selected."""
        ship_via = self.cleaned_data.get("ship_via")
        if not ship_via:
            raise forms.ValidationError("A shipping method must be selected.")
        return ship_via


class OrderLineForm(forms.Form):
    """
    Form for individual order line items.
    Allows selection of product and quantity.
    Product details are stored in hidden fields to persist through POST.
    """

    product = forms.ModelChoiceField(
        queryset=Products.objects.filter(discontinued=0).order_by("product_name"),
        empty_label="-- Select a product --",
        widget=forms.Select(
            attrs={
                "class": "form-select product-select",
                "onchange": "updateProductInfo($(this))",
            }
        ),
        label="Product",
    )

    quantity = forms.IntegerField(
        min_value=1,
        initial=1,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control text-end",
                "min": "1",
                "placeholder": "Qty",
            }
        ),
        label="Quantity",
    )

    # Hidden fields to store product details (persist through POST)
    product_category = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
    )

    product_unit_price = forms.DecimalField(
        required=False,
        widget=forms.HiddenInput(),
    )

    product_quantity_per_unit = forms.CharField(
        required=False,
        widget=forms.HiddenInput(),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Customize how products display in the dropdown
        self.fields["product"].label_from_instance = (
            # Dont need to display price in dropdown since I am displaying unit price in the row.
            # lambda obj: f"{obj.product_name} - ${obj.unit_price}"
            lambda obj: f"{obj.product_name}"
        )


# Create a formset for multiple order items
OrderLineItemFormSet = formset_factory(
    OrderLineForm,
    extra=1,  # Start with 1 empty form
    can_delete=True,  # Allow deletion of items
    min_num=1,  # Require at least 1 item
    validate_min=True,
)


class CustomerLoginForm(forms.Form):
    """Form for customer login"""

    customer = forms.ModelChoiceField(
        queryset=Customers.objects.all().order_by("company_name"),
        empty_label="-- Select a customer --",
        label="Customer",
        widget=forms.Select(
            attrs={
                "class": "form-select",
                "autofocus": True,
            }
        ),
    )

    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your password",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize how customers display in the dropdown
        self.fields["customer"].label_from_instance = (
            lambda obj: f"{obj.company_name} ({obj.customer_id})"
        )


class EmployeeLoginForm(forms.Form):
    """Form for employee login"""

    employee = forms.ModelChoiceField(
        queryset=Employees.objects.all().order_by("last_name", "first_name"),
        empty_label="-- Select an employee --",
        label="Employee",
        widget=forms.Select(
            attrs={
                "class": "form-select",
                "autofocus": True,
            }
        ),
    )

    password = forms.CharField(
        label="Password (Last Name)",
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter your last name",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Customize how employees display in the dropdown
        self.fields["employee"].label_from_instance = (
            lambda obj: f"{obj.first_name} {obj.last_name} - {obj.title or 'Employee'}"
        )
