import os
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker, Session

DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://library:library@localhost:5432/member_db"
)
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Member(Base):
    __tablename__ = "members"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)


Base.metadata.create_all(bind=engine)


class MemberCreate(BaseModel):
    name: str
    email: str


class MemberOut(BaseModel):
    id: int
    name: str
    email: str
    model_config = {"from_attributes": True}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app = FastAPI(title="Member Service")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/members", response_model=MemberOut, status_code=201)
def create_member(data: MemberCreate, db: Session = Depends(get_db)):
    if db.query(Member).filter(Member.email == data.email).first():
        raise HTTPException(status_code=409, detail="Bu e-posta zaten kayitli")
    member = Member(name=data.name, email=data.email)
    db.add(member)
    db.commit()
    db.refresh(member)
    return member


@app.get("/members", response_model=list[MemberOut])
def list_members(db: Session = Depends(get_db)):
    return db.query(Member).all()


@app.get("/members/{member_id}", response_model=MemberOut)
def get_member(member_id: int, db: Session = Depends(get_db)):
    member = db.get(Member, member_id)
    if member is None:
        raise HTTPException(status_code=404, detail="Uye bulunamadi")
    return member