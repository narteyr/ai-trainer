"""Course / training plan schemas, plus the interactive course-player artifact.

`CoursePlan` is the intermediate planning output of the LangGraph pipeline.
`Course` is the final deliverable: the JSON rendered by the frontend course
player and edited (via validated operations only) by the chat assistant.
Original source slide images are referenced untouched — explanations,
checkpoints and quizzes live beside the slide, never on it.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from .slide import QuizQuestion


class Module(BaseModel):
    module_id: str = ""
    title: str
    learning_objectives: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    estimated_minutes: int = 10
    source_pages: list[int] = Field(default_factory=list)


class CoursePlan(BaseModel):
    title: str = "Training Course"
    audience: str = ""
    training_goal: str = ""
    modules: list[Module] = Field(default_factory=list)


# ---- course-player deliverable ----

class CourseResource(BaseModel):
    label: str
    detail: str = ""
    href: str = ""


class Checkpoint(BaseModel):
    prompt: str
    kind: str = "knowledge"  # knowledge | system | role


class CourseLesson(BaseModel):
    id: str
    eyebrow: str = ""
    title: str = ""
    summary: str = ""
    points: list[str] = Field(default_factory=list)
    callout: str = ""
    checkpoint: Checkpoint | None = None
    quiz: QuizQuestion | None = None
    speaker_notes: str = ""
    layout: str = "content"  # content | overview | closing | quiz
    # Untouched source evidence. slide_image_url is what the player renders;
    # slide_image_id keeps the storage reference for PPTX export.
    slide_image_id: str | None = None
    slide_image_url: str = ""
    source_page: int | None = None
    source_file: str = ""


class CourseSection(BaseModel):
    id: str
    title: str
    summary: str = ""
    lessons: list[CourseLesson] = Field(default_factory=list)


class RoleLessonRef(BaseModel):
    ref: str  # id of a canonical lesson in sections
    role_note: str = ""


class RoleSection(BaseModel):
    id: str
    title: str
    audience_type: str = "role"  # role | system | source
    summary: str = ""
    lessons: list[RoleLessonRef] = Field(default_factory=list)


class Course(BaseModel):
    course_id: str
    job_id: str = ""
    document_id: str = ""
    title: str = "Training Course"
    subtitle: str = ""
    version: str = ""
    audience: str = ""
    training_goal: str = ""
    resources: list[CourseResource] = Field(default_factory=list)
    sections: list[CourseSection] = Field(default_factory=list)
    role_sections: list[RoleSection] = Field(default_factory=list)
    revision: int = 0
    created_at: str = ""
    updated_at: str = ""
