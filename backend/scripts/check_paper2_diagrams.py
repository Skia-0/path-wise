"""
Check that every Paper 2 diagram (and Paper 1 diagram) is actually in the Supabase storage bucket.

Run from the backend folder (venv active, .env filled in):
    python -m scripts.check_paper2_diagrams

For each question that has a diagram it requests the public URL and prints OK or MISSING.
For every MISSING file it also says whether the image exists in the local "Past Q diagrams" folder,
so you know exactly which files to upload and under which path.
"""
import os
from pathlib import Path
from urllib.parse import quote

import httpx

from app.db.supabase_client import get_supabase_client

BUCKET = "question-diagrams"
REPO_ROOT = Path(__file__).resolve().parents[2]


def public_url(base: str, path: str) -> str:
    encoded = "/".join(quote(part, safe="") for part in path.split("/"))
    return f"{base.rstrip('/')}/storage/v1/object/public/{BUCKET}/{encoded}"


def find_local(filename: str):
    for p in (REPO_ROOT / "Past Q diagrams").rglob(filename):
        return p
    return None


def main() -> None:
    base = os.getenv("SUPABASE_URL", "").strip()
    if not base:
        raise SystemExit("SUPABASE_URL is not set in backend/.env")
    supabase = get_supabase_client()
    rows = []
    for table in ("paper2_questions", "questions"):
        data = (
            supabase.table(table).select("subject, year, diagram_url").eq("has_diagram", True).execute().data or []
        )
        rows += [(table, r) for r in data if r.get("diagram_url")]
    print(f"Checking {len(rows)} diagram paths...\n")

    missing = 0
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        for table, r in rows:
            path = r["diagram_url"]
            ok = client.get(public_url(base, path)).status_code == 200
            if ok:
                continue
            missing += 1
            local = find_local(Path(path).name)
            where = f"local file: {local}" if local else "NOT FOUND LOCALLY EITHER"
            print(f"MISSING [{table}] {path}\n         {where}")
    print(f"\nDone. {missing} of {len(rows)} diagram files are missing from the '{BUCKET}' bucket.")
    if missing:
        print("Upload each missing file in Supabase > Storage > question-diagrams using EXACTLY the path shown above.")
        print("If the bucket is not public, also switch it to Public in the bucket settings.")


if __name__ == "__main__":
    main()
