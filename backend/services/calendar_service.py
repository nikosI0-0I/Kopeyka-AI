"""Owned calendar CRUD; marking paid does not create a transaction."""
from fastapi import HTTPException
from backend.models.calendar import CalendarEvent


def get_event(db, event_id):
    item = db.query(CalendarEvent).filter(CalendarEvent.id == event_id).first()
    if not item:
        raise HTTPException(404, "Planned expense not found.")
    return item


def save_event(db, payload, event_id=None):
    item = get_event(db, event_id) if event_id is not None else CalendarEvent()
    for key, value in payload.model_dump().items():
        setattr(item, key, value)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_event(db, event_id):
    db.delete(get_event(db, event_id))
    db.commit()
