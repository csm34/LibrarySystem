import json
import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

import pika
from fastapi import FastAPI, Depends
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://library:library@localhost:5432/notification_db"
)
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@localhost:5672/")

EXCHANGE = "library.events"        # olaylarin yayinlandigi "dagitim noktasi"
QUEUE = "notification.queue"       # bu servisin kendi kuyrugu
ROUTING_KEY = "book.*"             # book.borrowed, book.returned ...

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String, nullable=False)
    member_id = Column(Integer, nullable=True)
    book_id = Column(Integer, nullable=True)
    message = Column(String, nullable=False)
    created_at = Column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


Base.metadata.create_all(bind=engine)


def build_message(event: dict) -> str:
    event_type = event.get("event_type", "unknown")
    member_id = event.get("member_id")
    book_id = event.get("book_id")
    if event_type == "BookBorrowed":
        return (
            f"Uye {member_id}, kitap {book_id} odunc aldi. "
            f"Son iade tarihi: {event.get('due_date')}"
        )
    if event_type == "BookReturned":
        fine = event.get("fine_amount", 0)
        text = f"Uye {member_id}, kitap {book_id} iade etti."
        if fine:
            text += f" Gecikme cezasi: {fine} TL"
        return text
    return f"Bilinmeyen olay: {event_type}"


def handle_message(channel, method, properties, body):
    try:
        event = json.loads(body)
    except json.JSONDecodeError:
        # Okunamayan mesaj sonsuza kadar kuyrukta dolasmasin
        print("Gecersiz mesaj atlandi", flush=True)
        channel.basic_ack(delivery_tag=method.delivery_tag)
        return

    try:
        text = build_message(event)
        with SessionLocal() as db:
            db.add(
                Notification(
                    event_type=event.get("event_type", "unknown"),
                    member_id=event.get("member_id"),
                    book_id=event.get("book_id"),
                    message=text,
                )
            )
            db.commit()
    except Exception as exc:
        # Islenemediyse mesaji kuyruga geri koy, sonra tekrar denenecek
        print(f"Mesaj islenemedi, tekrar denenecek: {exc}", flush=True)
        time.sleep(2)
        channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        return

    print(f"[BILDIRIM] {text}", flush=True)
    # Onay (ack): mesaj basariyla islendi, kuyruktan silinebilir
    channel.basic_ack(delivery_tag=method.delivery_tag)


def consume_forever():
    """RabbitMQ'yu dinler. Baglanti kopsa da sonsuza kadar yeniden dener."""
    while True:
        try:
            connection = pika.BlockingConnection(pika.URLParameters(RABBITMQ_URL))
            channel = connection.channel()
            channel.exchange_declare(exchange=EXCHANGE, exchange_type="topic", durable=True)
            channel.queue_declare(queue=QUEUE, durable=True)
            channel.queue_bind(queue=QUEUE, exchange=EXCHANGE, routing_key=ROUTING_KEY)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE, on_message_callback=handle_message)
            print("RabbitMQ'ya baglandi, mesaj bekleniyor", flush=True)
            channel.start_consuming()
        except Exception as exc:
            print(f"RabbitMQ baglanti hatasi: {exc}. 5 sn sonra tekrar denenecek", flush=True)
            time.sleep(5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    threading.Thread(target=consume_forever, daemon=True).start()
    yield


app = FastAPI(title="Notification Service", lifespan=lifespan)


class NotificationOut(BaseModel):
    id: int
    event_type: str
    member_id: int | None = None
    book_id: int | None = None
    message: str
    created_at: datetime
    model_config = {"from_attributes": True}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/notifications", response_model=list[NotificationOut])
def list_notifications(db: Session = Depends(get_db)):
    return db.query(Notification).order_by(Notification.id.desc()).all()