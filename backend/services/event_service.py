from datetime import date

from backend.repositories import event_repository


def get_upcoming_events(db):
    #today and later, soonest first
    return event_repository.list_upcoming(db, date.today().isoformat())
