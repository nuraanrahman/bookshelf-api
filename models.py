from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class Book(SQLModel, table=True):
    """Database table model for a book in the bookshelf."""

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    author: str
    status: str = "to_read"  # "to_read" | "reading" | "finished"
    rating: Optional[int] = None  # 1–5, only meaningful when finished
    notes: Optional[str] = None
    added_at: datetime = Field(default_factory=datetime.now)
    finished_at: Optional[datetime] = None


class BookCreate(SQLModel):
    """Request body for POST /books."""

    title: str
    author: str
    status: str = "to_read"
    rating: Optional[int] = None
    notes: Optional[str] = None


class BookUpdate(SQLModel):
    """Request body for PUT /books/{id} — every field is optional."""

    title: Optional[str] = None
    author: Optional[str] = None
    status: Optional[str] = None
    rating: Optional[int] = None
    notes: Optional[str] = None
    finished_at: Optional[datetime] = None


class FinishBook(SQLModel):
    """Request body for POST /books/{id}/finish."""

    rating: Optional[int] = None  # 1–5
    notes: Optional[str] = None


class BookStats(SQLModel):
    """Response model for GET /books/stats."""

    total: int
    to_read: int
    reading: int
    finished: int
    average_rating: Optional[float]
