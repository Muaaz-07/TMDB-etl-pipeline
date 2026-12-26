from datetime import date

from pydantic import BaseModel, Field


class Movie(BaseModel):
    id: int = Field(gt=0)
    title: str = Field(min_length=1)
    original_language: str = Field(min_length=2)
    release_date: date
    genre_ids: list[int]
    popularity: float = Field(ge=0, allow_inf_nan=False)
    vote_average: float = Field(ge=0, le=10)
    vote_count: int = Field(ge=0)
