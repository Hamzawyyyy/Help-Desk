"""Campus choices shared by ticket creation and editing."""
import re
from app import db
from app.models import RequestType
from app.member2_auth.models import Department
from app.member5_platform.booking import Room


def optional_id(raw):
    if raw in (None, ""):
        return None
    raw = str(raw)
    if not re.fullmatch(r"[1-9][0-9]{0,18}", raw) or int(raw) > 9223372036854775807:
        raise ValueError("Invalid ID")
    return int(raw)


def location_values(data, ticket=None):
    values, errors = {}, []
    for field, model, label in (("department_id", Department, "department"), ("room_id", Room, "room")):
        raw = data.get(field, getattr(ticket, field, None))
        try:
            selected = optional_id(raw)
            row = db.session.get(model, selected) if selected else None
            if selected and row is None:
                raise ValueError("Missing choice")
            if model is Room and row is not None and not row.active:
                if ticket is None or ticket.room_id != selected:
                    raise ValueError("Inactive room")
            values[field] = selected
        except ValueError:
            errors.append(f"Choose a valid {label}.")
            values[field] = None
    building = data.get("building", getattr(ticket, "building", "") or "").strip()
    room = db.session.get(Room, values["room_id"]) if values["room_id"] else None
    if room is not None:
        if building and building != room.building:
            errors.append("The selected room must belong to the selected building.")
        building = room.building
    elif building and building not in db.session.scalars(db.select(Room.building)).all():
        if ticket is None or building != ticket.building:
            errors.append("Choose a valid building.")
    values["building"] = building
    return values, errors


def location_context(data=None, ticket=None):
    data = data if data is not None else {}
    departments = db.session.scalars(db.select(Department).order_by(Department.name)).all()
    rooms = db.session.scalars(db.select(Room).order_by(Room.building, Room.name)).all()
    buildings = sorted({room.building for room in rooms if room.building} |
                       ({ticket.building} if ticket and ticket.building else set()))
    return {"departments": departments, "buildings": buildings,
            "rooms": [room for room in rooms if room.active or (ticket and ticket.room_id == room.id)],
            "location": {field: str(data.get(field, getattr(ticket, field, "")) or "")
                         for field in ("department_id", "building", "room_id")}}


def request_type_values(data, department_id, ticket=None):
    try:
        selected = optional_id(data.get("request_type_id", getattr(ticket, "request_type_id", None)))
    except ValueError:
        return {}, ["Choose a valid request type."]
    if selected is None:
        return {"request_type_id": None}, []
    row = db.session.get(RequestType, selected)
    unchanged = ticket is not None and ticket.request_type_id == selected
    if row is None or row.department_id != department_id or (not row.active and not unchanged):
        return {}, ["Choose an active request type belonging to the selected department."]
    return {"request_type_id": selected}, []


def request_type_context(data, ticket=None):
    selected = str(data.get("request_type_id", getattr(ticket, "request_type_id", "")) or "")
    query = db.select(RequestType).join(Department).order_by(Department.name, RequestType.name)
    rows = db.session.scalars(query).all()
    return {"type_options": [row for row in rows if row.active or (ticket and row.id == ticket.request_type_id)],
            "selected_request_type": selected}
