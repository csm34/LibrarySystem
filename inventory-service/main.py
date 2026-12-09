import os
import httpx
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, update
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://library:library@localhost:5432/inventory_db"
)
BOOK_SERVICE_URL = os.getenv("BOOK_SERVICE_URL", "http://localhost:8001")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# Inventory Service sadece KOPYA SAYISINI tutar.
# Kitabin adi/yazari Book Service'te, burada sadece book_id var.
class Inventory(Base):
    __tablename__ = "inventory"
    id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, unique=True, nullable=False)
    total_copies = Column(Integer, nullable=False)
    available_copies = Column(Integer, nullable=False)


Base.metadata.create_all(bind=engine)


class InventoryCreate(BaseModel):
    book_id: int
    total_copies: int = Field(ge=1)


class InventoryOut(BaseModel):
    book_id: int
    total_copies: int
    available_copies: int
    model_config = {"from_attributes": True}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_item_or_404(db: Session, book_id: int) -> Inventory:
    item = db.query(Inventory).filter(Inventory.book_id == book_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Bu kitap icin stok kaydi yok")
    return item


app = FastAPI(title="Inventory Service")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/inventory", response_model=InventoryOut, status_code=201)
def create_inventory(data: InventoryCreate, db: Session = Depends(get_db)):
    # Book Service'e REST ile sor: bu kitap gercekten var mi?
    try:
        response = httpx.get(f"{BOOK_SERVICE_URL}/books/{data.book_id}", timeout=3)
    except httpx.RequestError:
        raise HTTPException(
            status_code=503, detail="Book Service'e ulasilamiyor, sonra tekrar deneyin"
        )
    if response.status_code == 404:
        raise HTTPException(status_code=404, detail="Boyle bir kitap yok")

    if db.query(Inventory).filter(Inventory.book_id == data.book_id).first():
        raise HTTPException(status_code=409, detail="Bu kitap icin stok zaten var")

    item = Inventory(
        book_id=data.book_id,
        total_copies=data.total_copies,
        available_copies=data.total_copies,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@app.get("/inventory", response_model=list[InventoryOut])
def list_inventory(db: Session = Depends(get_db)):
    return db.query(Inventory).all()


@app.get("/inventory/{book_id}", response_model=InventoryOut)
def get_inventory(book_id: int, db: Session = Depends(get_db)):
    return get_item_or_404(db, book_id)


@app.post("/inventory/{book_id}/reserve", response_model=InventoryOut)
def reserve_copy(book_id: int, db: Session = Depends(get_db)):
    get_item_or_404(db, book_id)
    # Tek SQL komutu: sadece stok varsa azalt (es zamanli isteklere karsi guvenli)
    result = db.execute(
        update(Inventory)
        .where(Inventory.book_id == book_id, Inventory.available_copies > 0)
        .values(available_copies=Inventory.available_copies - 1)
    )
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(status_code=409, detail="Musait kopya kalmadi")
    return get_item_or_404(db, book_id)


@app.post("/inventory/{book_id}/release", response_model=InventoryOut)
def release_copy(book_id: int, db: Session = Depends(get_db)):
    get_item_or_404(db, book_id)
    # Toplam kopya sayisini asmasin
    result = db.execute(
        update(Inventory)
        .where(
            Inventory.book_id == book_id,
            Inventory.available_copies < Inventory.total_copies,
        )
        .values(available_copies=Inventory.available_copies + 1)
    )
    db.commit()
    if result.rowcount == 0:
        raise HTTPException(status_code=409, detail="Tum kopyalar zaten rafta")
    return get_item_or_404(db, book_id)