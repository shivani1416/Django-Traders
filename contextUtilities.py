from datetime import datetime
from .cart_utils import get_cart_items


def today(request):
    """
    Adds today's date to the template context as 'today'.
    """
    return {"today": datetime.now().strftime("%A %B %d, %Y")}


def cart_context(request):
    """
    Adds shopping cart information to the template context.
    """
    cart_data = get_cart_items(request)
    return {
        "cart": cart_data,
        "cart_count": cart_data["count"],
        "cart_total": cart_data["total"],
    }
