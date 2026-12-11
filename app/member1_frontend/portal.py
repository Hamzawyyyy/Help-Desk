"""Member 1 — CampusHub portal: the campus service directory shown on the home page."""
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError
from app import db
from app.models import Ticket
from . import bp

# What each campus service helps with. Departments an admin adds that are not listed
# here still appear on the home page with a general description.
SERVICES = {
    "IT Services": ("💻", "Wi-Fi, university accounts, lab computers, printers and software."),
    "Facilities": ("🛠️", "Broken furniture, air conditioning, lighting, cleaning and room repairs."),
    "Library": ("📚", "Borrowing, study rooms, e-resources and library account issues."),
    "Student Affairs": ("🎓", "ID cards, certificates, activities and general student questions."),
}
GENERAL = ("🏫", "Questions and requests for this campus service.")


def campus_services():
    """The departments from the database (Member 2), or the default list if there are none.

    The icon and description an admin wrote on the Departments page win; if a
    department has none yet, the built-in text for well-known names is used.
    """
    departments = []
    try:
        from app.member2_auth.models import all_departments
        departments = all_departments()
    except ImportError:          # Member 2's folder not installed — use the default list
        pass
    except SQLAlchemyError:      # tables not created yet (before `flask db-upgrade`)
        db.session.rollback()
    if not departments:
        return [{"name": name, "icon": icon, "description": text} for name, (icon, text) in SERVICES.items()]
    services = []
    for department in departments:
        known_icon, known_text = SERVICES.get(department.name, GENERAL)
        own_icon = getattr(department, "icon", "") or GENERAL[0]
        services.append({
            "id": department.id,
            "name": department.name,
            "icon": own_icon if own_icon != GENERAL[0] else known_icon,
            "description": getattr(department, "description", "") or known_text,
        })
    return services


def open_request_count():
    """How many of the logged-in person's own requests are not resolved yet."""
    if not current_user.is_authenticated:
        return 0
    return db.session.scalar(db.select(db.func.count()).select_from(Ticket).where(
        Ticket.creator_id == current_user.id, Ticket.status != "Resolved"))


@bp.app_context_processor
def portal_helpers():
    return {"campus_services": campus_services, "open_request_count": open_request_count}