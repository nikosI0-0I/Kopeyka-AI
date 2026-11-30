"""Authenticated expense planner."""
from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from backend.core.dependencies import get_scoped_db
from backend.models.calendar import CalendarEvent
from backend.schemas.calendar import CalendarCreate, CalendarResponse
from backend.services.calendar_service import get_event, save_event, delete_event

router = APIRouter(prefix="/calendar", tags=["Calendar"])


@router.get("", response_model=list[CalendarResponse])
def events(start_date: date | None = None, end_date: date | None = None,
           skip: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500),
           db: Session = Depends(get_scoped_db)):
    query = db.query(CalendarEvent)
    if start_date:
        query = query.filter(CalendarEvent.date >= start_date)
    if end_date:
        query = query.filter(CalendarEvent.date <= end_date)
    return query.order_by(CalendarEvent.date, CalendarEvent.id).offset(skip).limit(limit).all()


@router.get("/{event_id}", response_model=CalendarResponse)
def event(event_id: int, db: Session = Depends(get_scoped_db)):
    return get_event(db, event_id)


@router.post("", response_model=CalendarResponse, status_code=201)
def create(payload: CalendarCreate, db: Session = Depends(get_scoped_db)):
    return save_event(db, payload)


@router.put("/{event_id}", response_model=CalendarResponse)
def edit(event_id: int, payload: CalendarCreate, db: Session = Depends(get_scoped_db)):
    return save_event(db, payload, event_id)


@router.delete("/{event_id}", status_code=204)
def delete(event_id: int, db: Session = Depends(get_scoped_db)):
    delete_event(db, event_id)
