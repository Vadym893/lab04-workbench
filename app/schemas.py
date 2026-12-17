"""Контракти даних між агентами: кожен агент повертає JSON за схемою."""

from typing import Literal

from pydantic import BaseModel, Field

FIBONACCI = (1, 2, 3, 5, 8, 13, 21)


class Estimate(BaseModel):
    story_id: str = Field(
        description="Story identifier exactly as in the backlog, e.g. US-3"
    )
    title: str = Field(description="Short title of the story")
    points: Literal[1, 2, 3, 5, 8, 13, 21] = Field(
        description="Story points from the Fibonacci series"
    )
    rationale: str = Field(
        description="One sentence: what drives the size (complexity, uncertainty, volume)"
    )


class Estimates(BaseModel):
    items: list[Estimate] = Field(
        description="Exactly one estimate for every backlog story"
    )


class PlannedItem(BaseModel):
    story_id: str = Field(description="Story identifier from the estimates")
    points: int = Field(
        description="Story points copied from the estimate, not changed"
    )
    assignee: str = Field(description="Team member responsible for the story")


class SprintPlan(BaseModel):
    sprint_goal: str = Field(description="One-sentence sprint goal")
    selected: list[PlannedItem] = Field(
        description="Stories taken into the sprint, highest priority first"
    )
    deferred: list[str] = Field(description="Story ids left in the product backlog")
    notes: list[str] = Field(description="Assumptions about capacity and ordering")


class Risk(BaseModel):
    story_id: str = Field(description="Story identifier the risk belongs to")
    description: str = Field(description="What can go wrong and why")
    impact: Literal["Low", "Medium", "High"]
    mitigation: str = Field(description="Concrete action that reduces the risk")


class RiskReview(BaseModel):
    risks: list[Risk] = Field(description="2-6 delivery risks for the backlog")


class Verdict(BaseModel):
    decision: Literal["APPROVE", "REVISE"]
    comments: list[str] = Field(
        description="Specific changes the capacity planner must make"
    )
