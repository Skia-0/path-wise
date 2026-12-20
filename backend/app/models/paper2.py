from typing import List, Optional
from pydantic import BaseModel, Field


class Paper2Question(BaseModel):
    id: str
    subject: str
    year: Optional[int] = None
    question_number: Optional[int] = None
    sub_question: Optional[str] = None
    topic_id: Optional[str] = None
    topic_name: str = "General"
    question_text: str
    has_diagram: bool = False
    diagram_url: Optional[str] = None
    marks: Optional[float] = None


class Paper2TopicOption(BaseModel):
    id: str
    name: str
    count: int


class Paper2Meta(BaseModel):
    subject: str
    topics: List[Paper2TopicOption]
    years: List[int]


class Paper2SolutionStep(BaseModel):
    title: str
    working: str


class Paper2Solution(BaseModel):
    question_id: str
    final_answer: str
    steps: List[Paper2SolutionStep]
    key_formulae: List[str] = []
    common_mistake: str = ""
    reference_answer: str = ""
    agrees_with_reference: bool = True
    is_ai_generated: bool = True


class Paper2SelfMark(BaseModel):
    question_id: str = Field(..., description="paper2_questions.id")
    got_it: bool
