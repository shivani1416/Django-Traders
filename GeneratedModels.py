"""
Auto-generated Django model module for the DjangoTraders project.

This module contains ORM models representing the database tables for a trading application.
Each model maps to a specific table and includes fields corresponding to table columns.
Foreign key relationships are defined to represent table associations.

Use this file as a reference for database structure and relationships.
Dont modulify this file directly as it is auto-generated and your changes will be lost when it is regenerated.
Instead, Copy and paste into models.py and modify classes as needed for custom behavior.

Models include classes for:
        - Categories: Product categories.
        - CustomerCustomerDemo: Many-to-many relationship between customers and customer demographics.
        - CustomerDemographics: Customer demographic information.
        - Customers: Customer details.
        - EmployeeTerritories: Many-to-many relationship between employees and territories.
        - Employees: Employee information, including self-referential manager relationship.
        - OrderDetails: Details of products in orders (order line items).
        - Orders: Order information, including customer, employee, and shipping details.
        - Products: Product details, including supplier and category.
        - Region: Geographic regions.
        - Shippers: Shipping companies.
        - Suppliers: Product suppliers.
        - Territories: Sales territories, linked to regions.
        - UsStates: US state information.

Notes:
        - Some models use composite primary keys (not natively supported by Django).
        - ForeignKey and OneToOneField relationships use `models.DO_NOTHING` for `on_delete` behavior.
        - `managed = False` in Meta disables Django's migrations for these tables. More on this later.
        - Class and field names follow Python and Django conventions.
        - Field names and db_table values match the underlying database schema.

"""

from django.db import models


class Categories(models.Model):
    category_id = models.SmallIntegerField(primary_key=True)
    category_name = models.CharField(max_length=15)
    description = models.TextField(blank=True, null=True)
    picture = models.BinaryField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = "categories"


class Customers(models.Model):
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
    password = models.CharField(
        db_column="Password", max_length=64, blank=True, null=True
    )  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = "customers"


class Employees(models.Model):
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


class OrderDetails(models.Model):
    pk = models.CompositePrimaryKey("order_id", "product_id")
    order = models.ForeignKey("Orders", models.DO_NOTHING)
    product = models.ForeignKey("Products", models.DO_NOTHING)
    unit_price = models.FloatField()
    quantity = models.SmallIntegerField()
    discount = models.FloatField()

    class Meta:
        managed = False
        db_table = "order_details"


class Orders(models.Model):
    order_id = models.SmallIntegerField(primary_key=True)
    customer = models.ForeignKey(Customers, models.DO_NOTHING, blank=True, null=True)
    employee = models.ForeignKey(Employees, models.DO_NOTHING, blank=True, null=True)
    order_date = models.DateField(blank=True, null=True)
    required_date = models.DateField(blank=True, null=True)
    shipped_date = models.DateField(blank=True, null=True)
    ship_via = models.ForeignKey(
        "Shippers", models.DO_NOTHING, db_column="ship_via", blank=True, null=True
    )
    freight = models.FloatField(blank=True, null=True)
    ship_name = models.CharField(max_length=40, blank=True, null=True)
    ship_address = models.CharField(max_length=60, blank=True, null=True)
    ship_city = models.CharField(max_length=15, blank=True, null=True)
    ship_region = models.CharField(max_length=15, blank=True, null=True)
    ship_postal_code = models.CharField(max_length=10, blank=True, null=True)
    ship_country = models.CharField(max_length=15, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "orders"


class Products(models.Model):
    product_id = models.SmallIntegerField(primary_key=True)
    product_name = models.CharField(max_length=40)
    supplier = models.ForeignKey("Suppliers", models.DO_NOTHING, blank=True, null=True)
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


class Shippers(models.Model):
    shipper_id = models.SmallIntegerField(primary_key=True)
    company_name = models.CharField(max_length=40)
    phone = models.CharField(max_length=24, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "shippers"


class Suppliers(models.Model):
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


# region Tables not used
class Region(models.Model):
    region_id = models.SmallIntegerField(primary_key=True)
    region_description = models.CharField(max_length=60)

    class Meta:
        managed = False
        db_table = "region"


class Territories(models.Model):
    territory_id = models.CharField(primary_key=True, max_length=20)
    territory_description = models.CharField(max_length=60)
    region = models.ForeignKey(Region, models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = "territories"


class UsStates(models.Model):
    state_id = models.SmallIntegerField(primary_key=True)
    state_name = models.CharField(max_length=100, blank=True, null=True)
    state_abbr = models.CharField(max_length=2, blank=True, null=True)
    state_region = models.CharField(max_length=50, blank=True, null=True)

    class Meta:
        managed = False
        db_table = "us_states"


class CustomerCustomerDemo(models.Model):
    pk = models.CompositePrimaryKey("customer_id", "customer_type_id")
    customer = models.ForeignKey("Customers", models.DO_NOTHING)
    customer_type = models.ForeignKey("CustomerDemographics", models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = "customer_customer_demo"


class CustomerDemographics(models.Model):
    customer_type_id = models.CharField(primary_key=True, max_length=5)
    customer_desc = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = "customer_demographics"


class EmployeeTerritories(models.Model):
    pk = models.CompositePrimaryKey("employee_id", "territory_id")
    employee = models.ForeignKey("Employees", models.DO_NOTHING)
    territory = models.ForeignKey("Territories", models.DO_NOTHING)

    class Meta:
        managed = False
        db_table = "employee_territories"


# endregion Tables not used
