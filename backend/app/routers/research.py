"""One-click export of the study data, for the researcher only."""
import csv
import io
import json
import zipfile
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response

from app.db.paging import fetch_all
from app.db.supabase_client import supabase_admin
from app.services.auth_service import get_current_user, is_researcher
from app.utils.logger import logger

router = APIRouter(prefix="/api/v1/research", tags=["Research"])

# Table -> column that gives a stable order for paging. These tables hold user ids but no names or emails.
EXPORT_TABLES = {
    "user_subjects": "user_id",
    "diagnostic_attempts": "id",
    "practice_sessions": "id",
    "attempt_answers": "id",
    "sus_responses": "id",
    "app_events": "id",
}


def _to_csv(rows) -> str:
    # utf-8-sig makes Excel read symbols such as the cedi sign correctly.
    out = io.StringIO()
    if rows:
        writer = csv.DictWriter(out, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else _plain(v) for k, v in row.items()})
    return out.getvalue()


def _plain(value):
    """Stops a spreadsheet from running text typed by a user as a formula."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


@router.get("/export")
def export_data(user=Depends(get_current_user)):
    if not is_researcher(str(user.id)):
        raise HTTPException(status_code=403, detail="This download is for the researcher only.")
    archive = io.BytesIO()
    try:
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            for table, order_by in EXPORT_TABLES.items():
                rows = fetch_all(lambda: supabase_admin.table(table).select("*").order(order_by))
                z.writestr(f"{table}.csv", _to_csv(rows).encode("utf-8-sig"))
    except Exception as e:
        logger.error(f"Research export failed: {e}")
        raise HTTPException(status_code=503, detail="Could not build the export. Please try again.")
    name = f"pathwise-data-{datetime.now(timezone.utc):%Y-%m-%d}.zip"
    return Response(
        archive.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
