"""
Compare the diagram paths stored in the database with the files that are REALLY in the bucket.

Run from the backend folder (venv active):
    python -m scripts.audit_diagram_paths            # report only
    python -m scripts.audit_diagram_paths --fix      # also update the DB where exactly one bucket file has the same file name

It prints: how many bucket files exist, how many stored paths match exactly, and for every
stored path that does not match, the bucket file with the same file name (if any).
Nothing is changed unless you pass --fix.
"""
import sys
from collections import defaultdict

from app.db.supabase_client import get_supabase_client

BUCKET = "question-diagrams"


def list_all(storage, prefix=""):
    """Recursively list every file path in the bucket."""
    out, offset = [], 0
    while True:
        items = storage.list(prefix, {"limit": 1000, "offset": offset}) or []
        for it in items:
            name = it["name"]
            full = f"{prefix}/{name}" if prefix else name
            if it.get("id") is None:  # folder
                out.extend(list_all(storage, full))
            else:
                out.append(full)
        if len(items) < 1000:
            break
        offset += 1000
    return out


def main() -> None:
    fix = "--fix" in sys.argv
    sb = get_supabase_client()
    files = list_all(sb.storage.from_(BUCKET))
    print(f"Files in bucket: {len(files)}")
    if files:
        print("Sample bucket paths:")
        for f in files[:5]:
            print("   ", f)
    exact = set(files)
    by_name = defaultdict(list)
    for f in files:
        by_name[f.rsplit("/", 1)[-1]].append(f)

    total = ok = fixed = 0
    unmatched = []
    for table in ("questions", "paper2_questions"):
        rows = (sb.table(table).select("id, diagram_url").not_.is_("diagram_url", "null").execute().data or [])
        for r in rows:
            p = (r.get("diagram_url") or "").strip()
            if not p:
                continue
            total += 1
            if p in exact:
                ok += 1
                continue
            cands = by_name.get(p.rsplit("/", 1)[-1], [])
            unmatched.append((table, r["id"], p, cands))
            if fix and len(cands) == 1:
                sb.table(table).update({"diagram_url": cands[0]}).eq("id", r["id"]).execute()
                fixed += 1

    print(f"\nStored diagram paths: {total}; matching exactly: {ok}; not matching: {len(unmatched)}")
    for table, qid, p, cands in unmatched[:40]:
        print(f"\n[{table}] {qid}\n  stored : {p}")
        print("  bucket :", cands if cands else "NO FILE WITH THIS NAME IN THE BUCKET")
    if len(unmatched) > 40:
        print(f"\n... {len(unmatched) - 40} more not shown")
    if fix:
        print(f"\nUpdated {fixed} rows (only where exactly one bucket file had that name).")
    elif unmatched:
        print("\nRe-run with --fix to repoint rows where a single file name match exists.")


if __name__ == "__main__":
    main()
