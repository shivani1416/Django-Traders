"""
Cart utility functions for managing shopping cart session data.
"""


def get_cart(request):
    """Get the current shopping cart from session"""
    cart = request.session.get("cart", {})
    return cart


def add_to_cart(request, product_id, quantity=1):
    """Add a product to the shopping cart"""
    cart = get_cart(request)
    product_id = str(product_id)

    if product_id in cart:
        cart[product_id]["quantity"] += quantity
    else:
        cart[product_id] = {
            "quantity": quantity,
        }

    request.session["cart"] = cart
    request.session.modified = True
    return cart


def remove_from_cart(request, product_id):
    """Remove a product from the shopping cart"""
    cart = get_cart(request)
    product_id = str(product_id)

    if product_id in cart:
        del cart[product_id]
        request.session["cart"] = cart
        request.session.modified = True

    return cart


def update_cart_quantity(request, product_id, quantity):
    """Update quantity of a product in cart"""
    cart = get_cart(request)
    product_id = str(product_id)

    if quantity <= 0:
        return remove_from_cart(request, product_id)

    if product_id in cart:
        cart[product_id]["quantity"] = quantity
        request.session["cart"] = cart
        request.session.modified = True

    return cart


def clear_cart(request):
    """Clear the entire shopping cart"""
    request.session["cart"] = {}
    request.session.modified = True


def get_cart_items(request):
    """Get cart items with full product details"""
    from .models import Products

    cart = get_cart(request)
    items = []
    total = 0

    for product_id, item_data in cart.items():
        try:
            product = Products.objects.get(product_id=int(product_id))
            quantity = item_data["quantity"]
            subtotal = product.unit_price * quantity

            items.append(
                {
                    "product": product,
                    "quantity": quantity,
                    "subtotal": subtotal,
                }
            )
            total += subtotal
        except Products.DoesNotExist:
            continue

    return {
        "items": items,
        "total": total,
        "count": len(items),
    }
