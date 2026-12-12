"""Database layer (SQLAlchemy 2.x). SQLite by default; set DATABASE_URL for PostgreSQL.

Everything the app persists lives in the database, including the (compressed) bill image, so a
deployment needs one volume (SQLite) or one managed database, and nothing else.
"""
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, LargeBinary, String, Text, create_engine, event, func, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex[:16]


class Base(DeclarativeBase):
    pass


class Bill(Base):
    __tablename__ = "bills"
    id: Mapped[str] = mapped_column(String(16), primary_key=True, default=new_id)
    owner: Mapped[str] = mapped_column(String(64), index=True)  # sha256 of the visitor's session token
    filename: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(12), default="processing", index=True)  # processing | done | failed
    error: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    level1: Mapped[dict | None] = mapped_column(JSON, default=None)
    issues: Mapped[list | None] = mapped_column(JSON, default=None)
    context: Mapped[dict | None] = mapped_column(JSON, default=None)
    stats: Mapped[dict | None] = mapped_column(JSON, default=None)
    image: Mapped["BillImage"] = relationship(back_populates="bill", cascade="all, delete-orphan",
                                              uselist=False, lazy="select")
    qa: Mapped[list["QARecord"]] = relationship(back_populates="bill", cascade="all, delete-orphan",
                                                order_by="QARecord.created_at", lazy="selectin")


class BillImage(Base):
    __tablename__ = "bill_images"
    bill_id: Mapped[str] = mapped_column(ForeignKey("bills.id", ondelete="CASCADE"), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    bill: Mapped[Bill] = relationship(back_populates="image")


class QARecord(Base):
    __tablename__ = "qa"
    id: Mapped[str] = mapped_column(String(16), primary_key=True, default=new_id)
    bill_id: Mapped[str] = mapped_column(ForeignKey("bills.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    bill: Mapped[Bill] = relationship(back_populates="qa")


def make_session_factory(url: str) -> sessionmaker[Session]:
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    else:
        kwargs["pool_pre_ping"] = True
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _pragmas(conn, _):  # WAL = readers never block the writer; FK enforcement is off by default
            cur = conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA synchronous=NORMAL")
            cur.close()
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


# ---- queries ---------------------------------------------------------------------------------

def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat(timespec="seconds")


def bill_dict(b: Bill) -> dict:
    """Full JSON shape returned by the API (same fields as before, plus status/error)."""
    return {"id": b.id, "filename": b.filename, "created_at": _iso(b.created_at), "status": b.status,
            "error": b.error, "level1": b.level1, "issues": b.issues or [], "context": b.context or {},
            "stats": b.stats or {}, "qa": [qa_dict(q) for q in b.qa]}


def qa_dict(q: QARecord) -> dict:
    return {"id": q.id, "question": q.question, "answer": q.answer, "created_at": _iso(q.created_at)}


def get_owned(db: Session, bill_id: str, owner: str) -> Bill | None:
    b = db.get(Bill, bill_id)
    return b if b is not None and b.owner == owner else None


def list_owned(db: Session, owner: str) -> list[Bill]:
    return list(db.scalars(select(Bill).where(Bill.owner == owner).order_by(Bill.created_at.desc())))


def count_owned(db: Session, owner: str) -> int:
    return db.scalar(select(func.count()).select_from(Bill).where(Bill.owner == owner)) or 0


def count_since(db: Session, since: datetime) -> int:
    return db.scalar(select(func.count()).select_from(Bill).where(Bill.created_at >= since)) or 0


def purge_older_than(db: Session, days: int) -> int:
    if days <= 0:
        return 0
    old = list(db.scalars(select(Bill).where(Bill.created_at < utcnow() - timedelta(days=days))))
    for b in old:
        db.delete(b)
    db.commit()
    return len(old)


def fail_stale(db: Session, minutes: int) -> int:
    stale = list(db.scalars(select(Bill).where(Bill.status == "processing",
                                               Bill.created_at < utcnow() - timedelta(minutes=minutes))))
    for b in stale:
        b.status, b.error = "failed", "The analysis was interrupted. Please upload the bill again."
    db.commit()
    return len(stale)
