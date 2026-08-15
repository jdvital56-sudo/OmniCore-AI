"""
Persistence for Module 2: dialogs, leads and agent notifications.

Uses SQLAlchemy. Defaults to SQLite (zero setup); with docker-compose it
uses PostgreSQL. Tables are created automatically on import.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from core.config import settings

logger = logging.getLogger("omnicore.storage")

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
)
Base = declarative_base()


class Lead(Base):
    __tablename__ = "leads"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(120), index=True)
    channel = Column(String(32))
    name = Column(String(120), default="")
    phone = Column(String(40), default="")
    budget = Column(Float, nullable=True)
    bedrooms = Column(Integer, nullable=True)
    area = Column(String(80), default="")
    move_in_date = Column(String(20), default="")
    temperature = Column(String(16), default="cold")
    score = Column(Integer, default=0)
    language = Column(String(8), default="en")
    status = Column(String(20), default="new")
    source_text = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.utcnow)


class Dialog(Base):
    __tablename__ = "dialogs"

    id = Column(Integer, primary_key=True)
    session_id = Column(String(120), index=True)
    channel = Column(String(32))
    state = Column(String(32), default="greeting")
    messages = Column(Text, default="[]")  # JSON list of {role, text, ts}
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True)
    lead_id = Column(Integer, nullable=True)
    kind = Column(String(32), default="hot_lead")
    message = Column(Text, default="")
    read = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session():
    return SessionLocal()


# --------------------------------------------------------------------------
# Dialog persistence helpers
# --------------------------------------------------------------------------

def save_message(session_id: str, channel: str, role: str, text: str) -> None:
    db = get_session()
    try:
        dialog = db.query(Dialog).filter_by(session_id=session_id).first()
        if dialog is None:
            dialog = Dialog(session_id=session_id, channel=channel)
            db.add(dialog)
        messages = json.loads(dialog.messages or "[]")
        messages.append({"role": role, "text": text,
                         "ts": datetime.utcnow().isoformat()})
        dialog.messages = json.dumps(messages[-100:])
        db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to persist dialog: %s", exc)
    finally:
        db.close()


def dialog_history(session_id: str, limit: int = 50) -> list[dict[str, Any]]:
    db = get_session()
    try:
        dialog = db.query(Dialog).filter_by(session_id=session_id).first()
        if not dialog:
            return []
        messages = json.loads(dialog.messages or "[]")
        return messages[-limit:]
    except Exception:  # noqa: BLE001
        return []
    finally:
        db.close()


def save_lead(lead_data: dict[str, Any]) -> Optional[Lead]:
    db = get_session()
    try:
        lead = Lead(**lead_data)
        db.add(lead)
        db.commit()
        db.refresh(lead)
        return lead
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to save lead: %s", exc)
        db.rollback()
        return None
    finally:
        db.close()


def list_leads(limit: int = 50) -> list[dict[str, Any]]:
    db = get_session()
    try:
        rows = db.query(Lead).order_by(Lead.created_at.desc()).limit(limit).all()
        return [_lead_dict(r) for r in rows]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to list leads: %s", exc)
        return []
    finally:
        db.close()


def _lead_dict(l: Lead) -> dict[str, Any]:
    return {
        "id": l.id,
        "session_id": l.session_id,
        "channel": l.channel,
        "name": l.name,
        "phone": l.phone,
        "budget": l.budget,
        "bedrooms": l.bedrooms,
        "area": l.area,
        "move_in_date": l.move_in_date,
        "temperature": l.temperature,
        "score": l.score,
        "language": l.language,
        "status": l.status,
        "created_at": l.created_at.isoformat() if l.created_at else "",
    }


def notify_agents(message: str, lead_id: Optional[int] = None, kind: str = "hot_lead") -> None:
    db = get_session()
    try:
        db.add(Notification(lead_id=lead_id, kind=kind, message=message))
        db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to persist notification: %s", exc)
    finally:
        db.close()
    logger.info("[AGENT NOTIFICATION] %s", message)


def list_notifications(unread_only: bool = False, limit: int = 50) -> list[dict[str, Any]]:
    db = get_session()
    try:
        q = db.query(Notification).order_by(Notification.created_at.desc())
        if unread_only:
            q = q.filter_by(read=0)
        return [
            {"id": n.id, "lead_id": n.lead_id, "kind": n.kind, "message": n.message,
             "read": bool(n.read),
             "created_at": n.created_at.isoformat() if n.created_at else ""}
            for n in q.limit(limit).all()
        ]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to list notifications: %s", exc)
        return []
    finally:
        db.close()
