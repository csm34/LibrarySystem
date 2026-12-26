import os
import socket
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy import create_engine, text, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://library:library@localhost:5432/book_db"
)
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# Book Service sadece kitabin BILGISINI tutar.
# Kac kopya oldugu Inventory Service'in isidir.
class Book(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    author = Column(String, nullable=False)
    isbn = Column(String, unique=True, nullable=True)


# Birden fazla kopya ayni anda acilirsa tabloyu yalnizca biri olustursun, digerleri beklesin.
with engine.begin() as conn:
    conn.execute(text("SELECT pg_advisory_xact_lock(1)"))
    Base.metadata.create_all(bind=conn)


class BookCreate(BaseModel):
    title: str
    author: str
    isbn: Optional[str] = None


class BookOut(BaseModel):
    id: int
    title: str
    author: str
    isbn: Optional[str] = None
    model_config = {"from_attributes": True}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="Book Service")
@app.middleware("http")
async def add_instance_header(request, call_next):
    response = await call_next(request)
    response.headers["X-Served-By"] = socket.gethostname()
    return response

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/books", response_model=BookOut, status_code=201)
def create_book(data: BookCreate, db: Session = Depends(get_db)):
    if data.isbn and db.query(Book).filter(Book.isbn == data.isbn).first():
        raise HTTPException(status_code=409, detail="Bu ISBN zaten kayitli")
    book = Book(title=data.title, author=data.author, isbn=data.isbn)
    db.add(book)
    db.commit()
    db.refresh(book)
    return book


@app.get("/books", response_model=list[BookOut])
def list_books(search: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Book)
    if search:
        like = f"%{search}%"
        query = query.filter(Book.title.ilike(like) | Book.author.ilike(like))
    return query.all()


@app.get("/books/{book_id}", response_model=BookOut)
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = db.get(Book, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="Kitap bulunamadi")
    return book