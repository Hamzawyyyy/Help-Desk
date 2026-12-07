"""Member 1 — reports and analytics for support agents and admins.

    /reports?days=30          the report page (support + admin)
    /reports/export.csv?days=30   the same requests as a CSV file (admin only)

The numbers reuse the other members' work: SLA results from Member 4's sla.py,
ratings from Member 4's TicketRating, and the change history for resolve times.
"""
import csv
import io
from collections import Counter
from datetime import timedelta
from flask import render_template, request, abort, Response
from flask_login import current_user, login_required
from app import db
from app.models import Ticket, User, CATEGORIES, PRIORITIES, utc_now
from . import bp

RANGES = (7, 30, 90)
DEFAULT_RANGE = 30
STAFF_ROLES = ("support", "admin")
CSV_DANGEROUS_START = ("=", "+", "-", "@", "\t", "\r")


def chosen_range():
    raw = request.args.get("days", "")
    return int(raw) if raw in {str(days) for days in RANGES} else DEFAULT_RANGE


def percent(part, whole):
    return round(100 * part / whole) if whole else 0


def build_report(days, now=None):
    from app.member4_workflow.models import TicketRating
    from app.member4_workflow.sla import resolved_at, sla_state
    now = now or utc_now()
    since = now - timedelta(days=days)
    created = db.session.scalars(db.select(Ticket).where(Ticket.created_at >= since)
                                 .order_by(Ticket.id)).all()
    resolved = []
    for ticket in db.session.scalars(db.select(Ticket).where(Ticket.status == "Resolved")).all():
        when = resolved_at(ticket)
        if when >= since:
            resolved.append((ticket, when))
    hours = [(when - ticket.created_at).total_seconds() / 3600 for ticket, when in resolved]
    met = sum(1 for ticket, _ in resolved if sla_state(ticket, now) == "met")
    ratings = db.session.scalars(db.select(TicketRating).where(TicketRating.created_at >= since)).all()

    by_category = Counter(t.category for t in created)
    by_priority = Counter(t.priority for t in created)
    trend = []
    created_per_day = Counter(t.created_at.date() for t in created)
    resolved_per_day = Counter(when.date() for _, when in resolved)
    for offset in range(days - 1, -1, -1):
        day = (now - timedelta(days=offset)).date()
        trend.append({"day": day, "created": created_per_day[day], "resolved": resolved_per_day[day]})
    trend_max = max([1] + [max(d["created"], d["resolved"]) for d in trend])

    technicians = []
    for tech in db.session.scalars(db.select(User).where(User.role == "support").order_by(User.username)):
        done = [t for t, _ in resolved if t.assigned_to_id == tech.id]
        stars = [r.stars for r in ratings if r.ticket.assigned_to_id == tech.id]
        technicians.append({
            "user": tech,
            "assigned": sum(1 for t in created if t.assigned_to_id == tech.id),
            "resolved": len(done),
            "rating": round(sum(stars) / len(stars), 1) if stars else None,
        })

    return {
        "days": days, "since": since,
        "created": len(created), "resolved": len(resolved),
        "open_now": db.session.scalar(db.select(db.func.count()).select_from(Ticket)
                                      .where(Ticket.status != "Resolved")),
        "avg_hours": round(sum(hours) / len(hours), 1) if hours else None,
        "sla_percent": percent(met, len(resolved)) if resolved else None, "sla_met": met,
        "rating_avg": round(sum(r.stars for r in ratings) / len(ratings), 1) if ratings else None,
        "rating_count": len(ratings),
        "by_category": [(name, by_category[name], percent(by_category[name], len(created))) for name in CATEGORIES],
        "by_priority": [(name, by_priority[name], percent(by_priority[name], len(created))) for name in PRIORITIES],
        "trend": trend, "trend_max": trend_max,
        "technicians": technicians,
        "created_tickets": created,
    }


def require_staff():
    if current_user.role not in STAFF_ROLES:
        abort(403)


@bp.get("/reports")
@login_required
def reports():
    require_staff()
    return render_template("reports/index.html", report=build_report(chosen_range()), ranges=RANGES)


def safe_cell(value):
    """Stop spreadsheet programs from running a cell as a formula (CSV injection)."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(CSV_DANGEROUS_START) else text


@bp.get("/reports/export.csv")
@login_required
def export_report():
    if current_user.role != "admin":
        abort(403)
    from app.member4_workflow.sla import resolved_at, sla_state
    days = chosen_range()
    report = build_report(days)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "created_utc", "title", "category", "priority", "status", "requester",
                     "assigned_to", "resolved_utc", "sla", "rating"])
    for ticket in report["created_tickets"]:
        when = resolved_at(ticket)
        writer.writerow([safe_cell(value) for value in (
            ticket.id, ticket.created_at.strftime("%Y-%m-%d %H:%M"), ticket.title, ticket.category,
            ticket.priority, ticket.status, ticket.creator.username,
            ticket.assigned_to.username if ticket.assigned_to else "",
            when.strftime("%Y-%m-%d %H:%M") if when else "", sla_state(ticket),
            ticket.rating.stars if ticket.rating else "")])
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=campushub-report-{days}d.csv"})