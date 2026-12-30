from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from app.services import learn_service
from app.services.auth_service import get_current_user
from app.services.evaluation_service import log_app_event
from app.utils.logger import logger
from app.utils.rate_limiter import limiter

router = APIRouter(prefix="/api/v1/learn", tags=["Learning tools"])

SubjectName = Literal["Core Mathematics", "Elective Physics"]


class BookmarkChange(BaseModel):
    question_id: UUID
    saved: bool


class QuestionReport(BaseModel):
    question_id: UUID
    reason: Literal["wrong_answer", "unclear", "diagram", "other"]
    note: str = Field(default="", max_length=500)


def _run(action, message: str):
    try:
        return action()
    except Exception as e:
        logger.error(f"{message} {e}")
        raise HTTPException(status_code=503, detail=message)


@router.get("/progress")
def progress(subject: SubjectName, user=Depends(get_current_user)):
    return _run(lambda: learn_service.get_progress(str(user.id), subject), "Could not load your progress. Please try again.")


@router.get("/search")
@limiter.limit("60/minute")
def search(
    request: Request,
    subject: SubjectName,
    q: str = Query(min_length=2, max_length=80),
    user=Depends(get_current_user),
):
    text = q.strip()
    if len(text) < 2:
        raise HTTPException(status_code=422, detail="Type at least two letters to search.")
    return _run(lambda: learn_service.search_questions(subject, text), "Search is not working right now. Please try again.")


@router.get("/bookmarks")
def bookmarks(user=Depends(get_current_user)):
    return _run(lambda: learn_service.list_bookmarks(str(user.id)), "Could not load your saved questions. Please try again.")


@router.get("/bookmarks/ids")
def saved_ids(user=Depends(get_current_user)):
    return _run(lambda: learn_service.bookmark_ids(str(user.id)), "Could not load your saved questions. Please try again.")


@router.post("/bookmarks")
def change_bookmark(item: BookmarkChange, user=Depends(get_current_user)):
    _run(
        lambda: learn_service.set_bookmark(str(user.id), str(item.question_id), item.saved),
        "Could not save that question. Please try again.",
    )
    return {"saved": item.saved}


@router.post("/report")
@limiter.limit("20/minute")
async def report_question(request: Request, item: QuestionReport, user=Depends(get_current_user)):
    """A student flags a Paper 1 question. Stored as an app event for later review."""
    await log_app_event(
        str(user.id),
        "question_reported",
        {"question_id": str(item.question_id), "reason": item.reason, "note": item.note.strip()},
    )
    return {"status": "ok"}
