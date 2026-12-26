import json
import os
from datetime import date, timedelta
from typing import Optional

import httpx
import pika
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, Column, Integer, String, Date
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://library:library@localhost:5432/loan_db"
)
MEMBER_SERVICE_URL = os.getenv("MEMBER_SERVICE_URL", "http://localhost:8002")
INVENTORY_SERVICE_URL = os.getenv("INVENTORY_SERVICE_URL", "http://localhost:8003")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")
EXCHANGE = "library.events"

FINE_PER_DAY = 5  # gecikme cezasi: gunluk 5 TL

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# Loan Service sadece odunc KAYDINI tutar.
# Uye ve kitap bilgisi baska servislerde, burada sadece id'leri var.
class Loan(Base):
    __tablename__ = "loans"
    id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, nullable=False)
    book_id = Column(Integer, nullable=False)
    borrowed_date = Column(Date, nullable=False)
    due_date = Column(Date, nullable=False)
    returned_date = Column(Date, nullable=True)
    fine_amount = Column(Integer, nullable=False, default=0)
    status = Column(String, nullable=False, default="ACTIVE")  # ACTIVE / RETURNED


Base.metadata.create_all(bind=engine)


def publish_event(routing_key: str, event: dict) -> None:
    """RabbitMQ'ya olay yollar. Basarisiz olursa sadece loga yazar, istegi bozmaz."""
    try:
        params = pika.URLParameters(RABBITMQ_URL)
        params.socket_timeout = 3
        params.connection_attempts = 1
        connection = pika.BlockingConnection(params)
        channel = connection.channel()
        channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
        channel.basic_publish(
            exchange=EXCHANGE,
            routing_key=routing_key,
            body=json.dumps(event),
            properties=pika.BasicProperties(
                delivery_mode=2,  # kalici mesaj: RabbitMQ yeniden baslasa da kaybolmaz
                content_type="application/json",
            ),
        )
        connection.close()
        print(f"Olay yayinlandi: {routing_key}", flush=True)
    except Exception as exc:
        print(f"UYARI: olay yayinlanamadi ({routing_key}): {exc}", flush=True)


class LoanCreate(BaseModel):
    member_id: int
    book_id: int
    # Normalde 14 gun. Gecikme cezasini test etmek icin negatif de verilebilir.
    due_days: int = Field(default=14, ge=-60, le=60)


class LoanOut(BaseModel):
    id: int
    member_id: int
    book_id: int
    borrowed_date: date
    due_date: date
    returned_date: Optional[date] = None
    fine_amount: int
    status: str
    model_config = {"from_attributes": True}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="Loan Service")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/loans", response_model=LoanOut, status_code=201)
def create_loan(data: LoanCreate, db: Session = Depends(get_db)):
    # 1) Member Service'e sor: bu uye var mi?
    try:
        r = httpx.get(f"{MEMBER_SERVICE_URL}/members/{data.member_id}", timeout=3)
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Member Service'e ulasilamiyor")
    if r.status_code == 404:
        raise HTTPException(status_code=404, detail="Uye bulunamadi")

    # 2) Inventory Service'ten bir kopya ayir
    try:
        r = httpx.post(
            f"{INVENTORY_SERVICE_URL}/inventory/{data.book_id}/reserve", timeout=3
        )
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Inventory Service'e ulasilamiyor")
    if r.status_code == 404:
        raise HTTPException(status_code=404, detail="Bu kitap icin stok kaydi yok")
    if r.status_code == 409:
        raise HTTPException(status_code=409, detail="Musait kopya kalmadi")
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail="Inventory Service beklenmedik yanit verdi")

    # 3) Odunc kaydini olustur
    today = date.today()
    loan = Loan(
        member_id=data.member_id,
        book_id=data.book_id,
        borrowed_date=today,
        due_date=today + timedelta(days=data.due_days),
    )
    try:
        db.add(loan)
        db.commit()
        db.refresh(loan)
    except Exception:
        # Kayit yazilamadiysa ayirdigimiz kopyayi geri birak (telafi islemi)
        db.rollback()
        try:
            httpx.post(
                f"{INVENTORY_SERVICE_URL}/inventory/{data.book_id}/release", timeout=3
            )
        except httpx.RequestError:
            pass
        raise HTTPException(status_code=500, detail="Odunc kaydi olusturulamadi")

    # 4) Olayi yayinla (asenkron): Notification Service bunu kendi zamaninda isler
    publish_event(
        "book.borrowed",
        {
            "event_type": "BookBorrowed",
            "loan_id": loan.id,
            "member_id": loan.member_id,
            "book_id": loan.book_id,
            "due_date": loan.due_date.isoformat(),
        },
    )
    return loan


@app.post("/loans/{loan_id}/return", response_model=LoanOut)
def return_loan(loan_id: int, db: Session = Depends(get_db)):
    # Satiri kilitle: ayni kaydin es zamanli iki iadesinden yalnizca biri islensin
    loan = db.get(Loan, loan_id, with_for_update=True)
    if loan is None:
        raise HTTPException(status_code=404, detail="Odunc kaydi bulunamadi")
    if loan.status == "RETURNED":
        raise HTTPException(status_code=409, detail="Bu kitap zaten iade edilmis")

    # Once kopyayi geri birak. Inventory kapaliysa iade tamamlanmaz, sonra tekrar denenir.
    try:
        r = httpx.post(
            f"{INVENTORY_SERVICE_URL}/inventory/{loan.book_id}/release", timeout=3
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=503, detail="Inventory Service'e ulasilamiyor, iade sonra tekrar denenmeli"
        )
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail="Inventory Service beklenmedik yanit verdi")

    # Gecikme cezasi: kac gun gec kaldiysa gun sayisi x 5 TL
    today = date.today()
    days_late = max((today - loan.due_date).days, 0)
    loan.returned_date = today
    loan.fine_amount = days_late * FINE_PER_DAY
    loan.status = "RETURNED"
    db.commit()
    db.refresh(loan)

    publish_event(
        "book.returned",
        {
            "event_type": "BookReturned",
            "loan_id": loan.id,
            "member_id": loan.member_id,
            "book_id": loan.book_id,
            "fine_amount": loan.fine_amount,
        },
    )
    return loan


@app.get("/loans", response_model=list[LoanOut])
def list_loans(db: Session = Depends(get_db)):
    return db.query(Loan).all()


@app.get("/loans/{loan_id}", response_model=LoanOut)
def get_loan(loan_id: int, db: Session = Depends(get_db)):
    loan = db.get(Loan, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail="Odunc kaydi bulunamadi")
    return loan