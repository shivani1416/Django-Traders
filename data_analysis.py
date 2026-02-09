"""
Not Complete ... not called.
Simple AI agent helpers for teaching/demo purposes.

This module provides rule-based (deterministic) responses for analyzing
customer purchase data using pattern matching and statistical analysis.

Functions:
 - summarize_categories_df(df): returns numeric summary + text
 - summarize_products_df(df): returns product-level summary + text
 - detect_anomalies(df): simple z-score anomalies
 - customer_chat(customer, query): rule-based conversational responses

Usage: import functions into views and call with a Customer object.
"""

from __future__ import annotations
from typing import Dict, Any, List
import pandas as pd
import math


def summarize_categories_df(df: pd.DataFrame) -> Dict[str, Any]:
    """Return a compact summary and top categories.

    Expects df with columns: 'Category' and 'Amount'.
    """
    if df is None or df.empty:
        return {"total": 0.0, "top": [], "summary": "No category data."}

    df = df.copy()
    df["Amount"] = df["Amount"].astype(float)
    total = float(df["Amount"].sum())
    mean = float(df["Amount"].mean())
    top = df.sort_values("Amount", ascending=False).head(5)

    top_list = [
        {
            "Category": r["Category"],
            "Amount": float(r["Amount"]),
            "Percent": round(100 * r["Amount"] / total, 1) if total else 0,
        }
        for _, r in top.iterrows()
    ]

    summary = f"Total spent: ${total:,.2f}. Average category spend ${mean:,.2f}. Top categories: {', '.join([t['Category'] for t in top_list])}."

    return {"total": total, "mean": mean, "top": top_list, "summary": summary}


def summarize_products_df(df: pd.DataFrame) -> Dict[str, Any]:
    """Return a compact summary and top products.

    Expects df with columns: 'Product', 'Category', 'Quantity', and 'Amount'.
    """
    if df is None or df.empty:
        return {"total": 0.0, "top": [], "summary": "No product data."}

    df = df.copy()
    df["Amount"] = df["Amount"].astype(float)
    df["Quantity"] = df["Quantity"].astype(int)

    total = float(df["Amount"].sum())
    mean = float(df["Amount"].mean())
    total_qty = int(df["Quantity"].sum())
    top = df.sort_values("Amount", ascending=False).head(10)

    top_list = [
        {
            "Product": r["Product"],
            "Category": r["Category"],
            "Quantity": int(r["Quantity"]),
            "Amount": float(r["Amount"]),
            "Percent": round(100 * r["Amount"] / total, 1) if total else 0,
        }
        for _, r in top.iterrows()
    ]

    summary = f"Total spent: ${total:,.2f} across {len(df)} unique products. Total units: {total_qty:,}. Average product spend: ${mean:,.2f}. Top product: {top_list[0]['Product'] if top_list else 'N/A'}."

    return {
        "total": total,
        "mean": mean,
        "total_quantity": total_qty,
        "top": top_list,
        "summary": summary,
    }


def detect_anomalies(df: pd.DataFrame, z_thresh: float = 3.0) -> List[Dict[str, Any]]:
    """Naive z-score anomaly detection on Amount column.

    Returns list of rows with z-score > threshold.
    """
    if df is None or df.empty:
        return []

    vals = df["Amount"].astype(float)
    mean = vals.mean()
    std = vals.std(ddof=0) if vals.std(ddof=0) > 0 else 1.0
    z = (vals - mean) / std
    mask = z.abs() > z_thresh
    res = df[mask].copy()
    res["z_score"] = z[mask].round(2)
    return res.to_dict(orient="records")


def customer_chat(customer, query: str) -> Dict[str, Any]:
    """A tiny context-aware chat fallback for teaching:

    - Builds a small context from the customer's category and product data and
      produces a templated reply. This is NOT an LLM; it's deterministic
      and safe for classroom demos without external APIs.
    - Returns dict {"answer": str, "source": str}
    """
    # Try to get category data
    try:
        cat_info = customer.get_product_category_data()
        cat_df = pd.DataFrame(cat_info.get("category_data", []))
    except Exception:
        cat_df = pd.DataFrame()

    # Try to get product data
    try:
        prod_info = customer.get_product_data()
        prod_df = pd.DataFrame(prod_info.get("product_data", []))
    except Exception:
        prod_df = pd.DataFrame()

    cat_summary = summarize_categories_df(cat_df)
    prod_summary = summarize_products_df(prod_df)
    cat_anomalies = detect_anomalies(cat_df)
    prod_anomalies = detect_anomalies(prod_df)

    q = (query or "").strip().lower()

    # Check if query is asking about products specifically
    is_product_query = any(
        word in q for word in ["product", "item", "bought", "purchased"]
    )
    is_category_query = "category" in q or "categories" in q

    # Very small rule-based replies to common student queries
    if "summary" in q or "overview" in q:
        if is_product_query:
            answer = prod_summary["summary"]
            source = "generated_product_summary"
        else:
            # Default to both if not specific
            answer = cat_summary["summary"] + "\n\n" + prod_summary["summary"]
            source = "generated_summary"
    elif "top" in q or "best" in q or "most" in q:
        if is_product_query:
            if prod_summary["top"]:
                lines = [
                    f"{t['Product']} ({t['Category']}): ${t['Amount']:,.2f} - {t['Quantity']} units ({t['Percent']}%)"
                    for t in prod_summary["top"]
                ]
                answer = "Top products:\n" + "\n".join(lines)
            else:
                answer = "No product data available."
            source = "top_products"
        else:
            # Default to categories
            if cat_summary["top"]:
                lines = [
                    f"{t['Category']}: ${t['Amount']:,.2f} ({t['Percent']}%)"
                    for t in cat_summary["top"]
                ]
                answer = "Top categories:\n" + "\n".join(lines)
            else:
                answer = "No category data available."
            source = "top_categories"
    elif "anomaly" in q or "unusual" in q or "spike" in q:
        if is_product_query:
            if prod_anomalies:
                lines = [
                    f"{r.get('Product')}: ${r.get('Amount'):,} (z={r.get('z_score')})"
                    for r in prod_anomalies
                ]
                answer = "Product anomalies found:\n" + "\n".join(lines)
            else:
                answer = "No obvious product anomalies detected by z-score method."
            source = "product_anomalies"
        else:
            # Default to categories
            if cat_anomalies:
                lines = [
                    f"{r.get('Category')}: ${r.get('Amount'):,} (z={r.get('z_score')})"
                    for r in cat_anomalies
                ]
                answer = "Category anomalies found:\n" + "\n".join(lines)
            else:
                answer = "No obvious category anomalies detected by z-score method."
            source = "category_anomalies"
    else:
        # Default: return summary plus guidance
        answer = (
            cat_summary["summary"]
            + "\n\n"
            + prod_summary["summary"]
            + "\n\nYou can ask for 'top categories', 'top products', 'anomalies', or a 'summary'."
        )
        source = "default"

    return {"answer": answer, "source": source}
