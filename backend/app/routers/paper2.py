from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.models.paper2 import Paper2Meta, Paper2Question, Paper2SelfMark, Paper2Solution
from app.services.auth_service import get_current_user
from app.services.evaluation_service import log_app_event
from app.services import paper2_service
from app.utils.rate_limiter import limiter

router = APIRouter(prefix="/api/v1/paper2", tags=["Paper 2 Practice"])

ALLOWED_SUBJECTS = {"Core Mathematics", "Elective Physics"}


def _user_id(user: Any) -> str:
    if hasattr(user, "id") and getattr(user, "id"):
        return str(getattr(user, "id"))
    if isinstance(user, dict):
        return str(user.get("id") or user.get("sub") or "")
    return str(user)


def _check_subject(subject: str) -> str:
    if subject not in ALLOWED_SUBJECTS:
        raise HTTPException(status_code=422, detail="Unknown subject.")
    return subject


@router.get("/meta", response_model=Paper2Meta)
def paper2_meta(subject: str, current_user: Any = Depends(get_current_user)):
    try:
        return paper2_service.get_meta(_check_subject(subject))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Could not load Paper 2 topics: {e}")


@router.get("/questions", response_model=List[Paper2Question])
def paper2_questions(
    subject: str,
    topic_id: Optional[str] = None,
    year: Optional[int] = None,
    limit: int = Query(3, ge=1, le=10),
    current_user: Any = Depends(get_current_user),
):
    try:
        return paper2_service.get_questions(_check_subject(subject), topic_id, year, limit)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Could not load Paper 2 questions: {e}")


@router.get("/solution/{question_id}", response_model=Paper2Solution)
@limiter.limit("20/minute")
def paper2_solution(request: Request, question_id: str, current_user: Any = Depends(get_current_user)):
    try:
        solution = paper2_service.get_solution(question_id)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Could not load the solution: {e}")
    if solution is None:
        raise HTTPException(status_code=404, detail="Question not found.")
    return solution


@router.post("/self-mark")
async def paper2_self_mark(item: Paper2SelfMark, current_user: Any = Depends(get_current_user)):
    """Records the student's own verdict. Logged as an app event; it does not change BKT mastery."""
    await log_app_event(_user_id(current_user), "paper2_self_mark", {"question_id": item.question_id, "got_it": item.got_it})
    return {"status": "ok"}


@router.post("/report-solution")
async def paper2_report_solution(item: Paper2SelfMark, current_user: Any = Depends(get_current_user)):
    """Student flags a solution as wrong. Stored as an app event for later review."""
    await log_app_event(_user_id(current_user), "paper2_solution_reported", {"question_id": item.question_id})
    return {"status": "ok"}
