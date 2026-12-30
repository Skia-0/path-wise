from typing import Any, Callable, Dict, List

PAGE_SIZE = 1000  # Supabase returns at most this many rows per request


def fetch_all(build_query: Callable[[], Any]) -> List[Dict[str, Any]]:
    """Reads every row of a query, one page at a time. build_query must return a fresh, ordered query."""
    rows: List[Dict[str, Any]] = []
    while True:
        page = build_query().range(len(rows), len(rows) + PAGE_SIZE - 1).execute().data or []
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            return rows
