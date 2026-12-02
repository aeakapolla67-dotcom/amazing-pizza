import re
from difflib import SequenceMatcher
from .models import Product


def _normalize_thai(text: str) -> str:
    """Remove spaces, normalize Thai characters for matching."""
    text = text.strip().lower()
    text = re.sub(r"\s+", "", text)  # remove all whitespace
    text = text.replace("฿", "").replace(",", "")
    return text


def search_products(query: str):
    """
    Smart Thai product search:
    1. Exact match first
    2. Contains match (normalized)
    3. Fuzzy match as fallback
    """
    products = Product.objects.filter(is_active=True)
    if not query:
        return products

    q = query.strip()

    # 1. Exact contains (simple case)
    results = products.filter(name__icontains=q)
    if results.exists():
        return results

    # 2. Token-based search (break query into words)
    tokens = q.split()
    if len(tokens) > 1:
        token_results = products
        for token in tokens:
            token_results = token_results.filter(name__icontains=token)
        if token_results.exists():
            return token_results

    # 3. Normalized contains
    norm_q = _normalize_thai(q)
    all_products = list(products)
    matched = []
    for p in all_products:
        norm_name = _normalize_thai(p.name)
        if norm_q in norm_name or norm_name in norm_q:
            matched.append(p)

    if matched:
        return Product.objects.filter(id__in=[p.id for p in matched])

    # 4. Fuzzy fallback
    scored = []
    for p in all_products:
        norm_name = _normalize_thai(p.name)
        ratio = SequenceMatcher(None, norm_q, norm_name).ratio()
        if ratio > 0.3:
            scored.append((ratio, p))

    scored.sort(key=lambda x: -x[0])
    fuzzy_ids = [p.id for _, p in scored[:20]]
    if fuzzy_ids:
        return Product.objects.filter(id__in=fuzzy_ids)

    return products.none()
