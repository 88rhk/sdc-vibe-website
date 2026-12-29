from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

QuestionType = Literal["rating", "nps", "single_choice", "multi_choice", "short_text", "long_text", "yes_no"]
SurveyStatus = Literal["draft", "active", "closed"]
InsightStatus = Literal["open", "planned", "resolved", "dismissed"]


# Auth
class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=255)


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserCreateRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=255)
    role: Literal["admin", "viewer"] = "viewer"


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=255)
    new_password: str = Field(min_length=6, max_length=255)


# Questions & Surveys
class QuestionBase(BaseModel):
    id: Optional[str] = None
    type: QuestionType
    category: str = Field(default="General", max_length=60)
    prompt: str = Field(min_length=2, max_length=600)
    helper_text: str = Field(default="", max_length=400)
    options: Optional[Any] = None
    required: bool = True
    sort_order: int = 0
    is_archived: bool = False


class QuestionOut(QuestionBase):
    id: str
    survey_id: str

    model_config = {"from_attributes": True}


class SurveyCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=120)
    description: str = ""
    welcome_message: str = ""
    thank_you_message: str = "Thank you for sharing your feedback! It helps us make the next SDC Bootcamp even better."
    track: str = "Both"
    cohort: str = "Cohort 3"
    is_anonymous: bool = True
    prevent_duplicates: bool = True
    max_responses: Optional[int] = Field(default=None, ge=1)
    opens_at: Optional[datetime] = None
    closes_at: Optional[datetime] = None
    use_default_template: bool = False
    questions: Optional[list[QuestionBase]] = None


class SurveyUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    slug: Optional[str] = Field(default=None, max_length=120)
    description: Optional[str] = None
    welcome_message: Optional[str] = None
    thank_you_message: Optional[str] = None
    track: Optional[str] = None
    cohort: Optional[str] = None
    status: Optional[SurveyStatus] = None
    is_anonymous: Optional[bool] = None
    prevent_duplicates: Optional[bool] = None
    max_responses: Optional[int] = Field(default=None, ge=1)
    opens_at: Optional[datetime] = None
    closes_at: Optional[datetime] = None
    questions: Optional[list[QuestionBase]] = None


class SurveySummaryOut(BaseModel):
    id: str
    title: str
    slug: str
    description: str
    track: str
    cohort: str
    status: str
    is_anonymous: bool
    prevent_duplicates: bool
    max_responses: Optional[int]
    opens_at: Optional[datetime]
    closes_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    question_count: int = 0
    response_count: int = 0
    avg_rating: Optional[float] = None
    nps_score: Optional[float] = None


class SurveyDetailOut(SurveySummaryOut):
    welcome_message: str
    thank_you_message: str
    questions: list[QuestionOut]


# Public guest submission
class PublicSurveyOut(BaseModel):
    id: str
    title: str
    slug: str
    description: str
    welcome_message: str
    thank_you_message: str
    track: str
    cohort: str
    status: str
    is_anonymous: bool
    prevent_duplicates: bool
    is_accepting_responses: bool
    unavailable_reason: Optional[str] = None
    questions: list[QuestionOut]


class AnswerSubmit(BaseModel):
    question_id: str
    numeric_value: Optional[float] = None
    text_value: Optional[str] = None
    json_value: Optional[Any] = None


class ResponseSubmitRequest(BaseModel):
    track_selected: Optional[str] = None
    session_label: Optional[str] = None
    respondent_name: Optional[str] = Field(default=None, max_length=120)
    respondent_email: Optional[str] = Field(default=None, max_length=255)
    submission_token: Optional[str] = Field(default=None, max_length=128)
    answers: list[AnswerSubmit]


# ML Insights
class MLAnalyzeRequest(BaseModel):
    survey_id: Optional[str] = None


class MLInsightStatusUpdate(BaseModel):
    status: InsightStatus
