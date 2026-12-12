"""Validated ticket search; callers apply visibility before using this module."""
from datetime import date, datetime, time, timedelta
from flask import request, url_for
from sqlalchemy import or_, case, false
from app import db
from app.models import Ticket, User, RequestType, CATEGORIES, PRIORITIES
from app.member2_auth.models import Department
from app.member5_platform.booking import Room
from .ticket_options import optional_id

STATUSES = ("Open", "In Progress", "Resolved")
SORTS = {"newest": "Newest first", "oldest": "Oldest first",
         "updated": "Recently updated", "priority": "Highest priority"}


def search_tickets(query):
    keys = ("q", "status", "priority", "category", "department_id", "request_type_id",
            "assigned_to_id", "building", "room_id", "from", "to", "sort")
    filters = {key: request.args.get(key, "").strip() for key in keys}
    filters["sort"] = filters["sort"] or "newest"
    errors = []
    keyword = filters["q"]
    if len(keyword) > 200:
        errors.append("Search text must be at most 200 characters.")
    elif keyword:
        matches = [Ticket.title.icontains(keyword, autoescape=True),
                   Ticket.description.icontains(keyword, autoescape=True)]
        try:
            identifier = optional_id(keyword)
        except ValueError:
            identifier = None
        if identifier:
            matches.append(Ticket.id == identifier)
        query = query.where(or_(*matches))
    for key, allowed in (("status", STATUSES), ("priority", PRIORITIES), ("category", CATEGORIES)):
        value = filters[key]
        if value:
            if value not in allowed:
                errors.append(f"Choose a valid {key}.")
            else:
                query = query.where(getattr(Ticket, key) == value)
    selected_ids = {}
    for key, model in (("department_id", Department), ("request_type_id", RequestType),
                       ("assigned_to_id", User), ("room_id", Room)):
        value = filters[key]
        if not value:
            continue
        if value == "none":
            query = query.where(getattr(Ticket, key).is_(None))
            continue
        try:
            identifier = optional_id(value)
            row = db.session.get(model, identifier)
            if row is None or (model is User and row.role != "support"):
                raise ValueError("Missing choice")
            selected_ids[key] = row
            query = query.where(getattr(Ticket, key) == identifier)
        except ValueError:
            errors.append(f"Choose a valid {key.removesuffix('_id').replace('_', ' ')}.")
    if "department_id" in selected_ids and "request_type_id" in selected_ids:
        if selected_ids["request_type_id"].department_id != selected_ids["department_id"].id:
            errors.append("The request type must belong to the selected department.")
    building = filters["building"]
    if len(building) > 80:
        errors.append("Building must be at most 80 characters.")
    elif building:
        query = query.where(Ticket.building == building)
    dates = {}
    for key in ("from", "to"):
        if filters[key]:
            try:
                # Restrict to ISO calendar dates; disallow compact and week-date spellings.
                value = date.fromisoformat(filters[key])
                if value.isoformat() != filters[key] or value.year == 9999:
                    raise ValueError("Invalid date")
                dates[key] = value
            except ValueError:
                errors.append("Use valid YYYY-MM-DD dates before year 9999.")
    if "from" in dates:
        query = query.where(Ticket.created_at >= datetime.combine(dates["from"], time.min))
    if "to" in dates:
        query = query.where(Ticket.created_at < datetime.combine(dates["to"] + timedelta(days=1), time.min))
    if "from" in dates and "to" in dates and dates["from"] > dates["to"]:
        errors.append("The start date must not be after the end date.")
    orders = {"newest": Ticket.created_at.desc(), "oldest": Ticket.created_at.asc(),
              "updated": Ticket.updated_at.desc(),
              "priority": case((Ticket.priority == "High", 0), (Ticket.priority == "Medium", 1), else_=2)}
    if filters["sort"] not in SORTS:
        errors.append("Choose a valid sort order.")
    raw_page = request.args.get("page", "1")
    try:
        page_number = optional_id(raw_page)
        if page_number is None or page_number > 1000000:
            raise ValueError("Invalid page")
    except ValueError:
        errors.append("Choose a valid page number.")
        page_number = 1
    if errors:
        query = query.where(false())
        page_number = 1
    page = db.paginate(query.order_by(orders.get(filters["sort"], orders["newest"]), Ticket.id.desc()),
                       page=page_number, per_page=20, error_out=not errors)
    def page_url(number):
        return url_for("tickets.list_tickets", **{k: v for k, v in filters.items() if v}, page=number)
    choices = {"status": STATUSES, "priority": PRIORITIES, "category": CATEGORIES,
               "department_id": db.session.scalars(db.select(Department).order_by(Department.name)).all(),
               "request_type_id": db.session.scalars(db.select(RequestType).order_by(RequestType.name)).all(),
               "assigned_to_id": db.session.scalars(db.select(User).where(User.role == "support").order_by(User.username)).all(),
               "room_id": db.session.scalars(db.select(Room).order_by(Room.name)).all()}
    return {"page": page, "filters": filters, "filter_choices": choices,
            "sort_choices": SORTS, "search_errors": errors, "page_url": page_url}
