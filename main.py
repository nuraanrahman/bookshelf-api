from contextlib import asynccontextmanager
from datetime import datetime
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from sqlmodel import Session, select

from database import create_db_and_tables, get_session
from models import Book, BookCreate, BookStats, BookUpdate, FinishBook


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create database tables on startup."""
    create_db_and_tables()
    yield


app = FastAPI(
    title="Bookshelf API",
    description="Track books you want to read, are reading, and have finished.",
    version="1.0.0",
    lifespan=lifespan,
)

VALID_STATUSES = {"to_read", "reading", "finished"}


# ---------------------------------------------------------------------------
# POST /books
# ---------------------------------------------------------------------------

@app.post("/books", response_model=Book, status_code=201, tags=["books"])
def add_book(book_data: BookCreate, session: Session = Depends(get_session)):
    """Add a new book to the bookshelf.

    Defaults to status 'to_read' if not provided.
    """
    if book_data.status not in VALID_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {sorted(VALID_STATUSES)}",
        )
    if book_data.rating is not None and not (1 <= book_data.rating <= 5):
        raise HTTPException(status_code=422, detail="rating must be between 1 and 5")

    book = Book.model_validate(book_data)
    session.add(book)
    session.commit()
    session.refresh(book)
    return book


# ---------------------------------------------------------------------------
# GET /books/stats  — must come BEFORE /books/{book_id}
# ---------------------------------------------------------------------------

@app.get("/books/stats", response_model=BookStats, tags=["books"])
def get_stats(session: Session = Depends(get_session)):
    """Return counts by status and the average rating of finished books."""
    all_books: Sequence[Book] = session.exec(select(Book)).all()

    finished_books = [b for b in all_books if b.status == "finished"]
    rated_books = [b.rating for b in finished_books if b.rating is not None]

    return BookStats(
        total=len(all_books),
        to_read=sum(1 for b in all_books if b.status == "to_read"),
        reading=sum(1 for b in all_books if b.status == "reading"),
        finished=len(finished_books),
        average_rating=round(sum(rated_books) / len(rated_books), 2) if rated_books else None,
    )


# ---------------------------------------------------------------------------
# GET /books
# ---------------------------------------------------------------------------

@app.get("/books", response_model=List[Book], tags=["books"])
def list_books(
    status: Optional[str] = Query(default=None, description="Filter by status"),
    session: Session = Depends(get_session),
):
    """List all books, optionally filtered by status.

    Example: GET /books?status=reading
    """
    if status is not None and status not in VALID_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {sorted(VALID_STATUSES)}",
        )

    query = select(Book)
    if status:
        query = query.where(Book.status == status)

    return session.exec(query).all()


# ---------------------------------------------------------------------------
# GET /books/{book_id}
# ---------------------------------------------------------------------------

@app.get("/books/{book_id}", response_model=Book, tags=["books"])
def get_book(book_id: int, session: Session = Depends(get_session)):
    """Get a single book by ID. Returns 404 if not found."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail=f"Book {book_id} not found")
    return book


# ---------------------------------------------------------------------------
# PUT /books/{book_id}
# ---------------------------------------------------------------------------

@app.put("/books/{book_id}", response_model=Book, tags=["books"])
def update_book(
    book_id: int,
    updates: BookUpdate,
    session: Session = Depends(get_session),
):
    """Partially update a book. Only provided fields are changed."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail=f"Book {book_id} not found")

    if updates.status is not None and updates.status not in VALID_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"status must be one of {sorted(VALID_STATUSES)}",
        )
    if updates.rating is not None and not (1 <= updates.rating <= 5):
        raise HTTPException(status_code=422, detail="rating must be between 1 and 5")

    # model_dump(exclude_unset=True) gives only the fields the caller sent
    changed = updates.model_dump(exclude_unset=True)
    for field, value in changed.items():
        setattr(book, field, value)

    session.add(book)
    session.commit()
    session.refresh(book)
    return book


# ---------------------------------------------------------------------------
# DELETE /books/{book_id}
# ---------------------------------------------------------------------------

@app.delete("/books/{book_id}", status_code=204, tags=["books"])
def delete_book(book_id: int, session: Session = Depends(get_session)):
    """Delete a book by ID. Returns 204 No Content on success."""
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail=f"Book {book_id} not found")

    session.delete(book)
    session.commit()


# ---------------------------------------------------------------------------
# POST /books/{book_id}/finish
# ---------------------------------------------------------------------------

@app.post("/books/{book_id}/finish", response_model=Book, tags=["books"])
def finish_book(
    book_id: int,
    finish_data: FinishBook,
    session: Session = Depends(get_session),
):
    """Mark a book as finished, optionally recording a rating and notes.

    Automatically sets finished_at to the current timestamp.
    """
    book = session.get(Book, book_id)
    if not book:
        raise HTTPException(status_code=404, detail=f"Book {book_id} not found")

    if finish_data.rating is not None and not (1 <= finish_data.rating <= 5):
        raise HTTPException(status_code=422, detail="rating must be between 1 and 5")

    book.status = "finished"
    book.finished_at = datetime.now()
    if finish_data.rating is not None:
        book.rating = finish_data.rating
    if finish_data.notes is not None:
        book.notes = finish_data.notes

    session.add(book)
    session.commit()
    session.refresh(book)
    return book
