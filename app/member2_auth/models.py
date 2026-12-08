"""Member 2 — database tables for campus people: departments and user profiles."""
from app import db
from app.models import User, utc_now

USER_TYPES = ("student", "staff")
# The icons an admin can choose for a department (shown on the home page).
DEPARTMENT_ICONS = ("🏫", "💻", "🛠️", "📚", "🎓", "🔬", "🧪", "🏥", "🍽️", "🚌", "🏟️", "💰",
                    "📝", "🖨️", "📶", "🔐", "🧹", "🌍", "🎨", "🎵")
DEFAULT_ICON = "🏫"
DESCRIPTION_MAX = 200


class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(DESCRIPTION_MAX), nullable=False, default="", server_default="")
    icon = db.Column(db.String(8), nullable=False, default=DEFAULT_ICON, server_default=DEFAULT_ICON)

    def __repr__(self):
        return f"<Department {self.name}>"


class UserProfile(db.Model):
    """Extra campus information for a user (one profile per user)."""
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    user_type = db.Column(db.String(10), nullable=False, default="student")
    university_id = db.Column(db.String(20), nullable=False, default="")
    phone = db.Column(db.String(20), nullable=False, default="")
    department_id = db.Column(db.Integer, db.ForeignKey("department.id"), nullable=True)
    user = db.relationship(User, backref=db.backref("profile", uselist=False,
                                                    cascade="all, delete-orphan"))
    department = db.relationship(Department)
    __table_args__ = (
        db.CheckConstraint("user_type IN ('student', 'staff')", name="profile_user_type"),
    )


def profile_for(user):
    """Return the user's profile, creating an empty one the first time."""
    profile = db.session.get(UserProfile, user.id)
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.session.add(profile)
        db.session.flush()
    return profile


def all_departments():
    return db.session.scalars(db.select(Department).order_by(Department.name)).all()


class DeactivatedAccount(db.Model):
    """A row here means the account is switched off and cannot be used."""
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    deactivated_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    deactivated_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)


class PasswordResetToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)   # we never store the token itself
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    user = db.relationship(User)


class AuditLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    target_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    action = db.Column(db.String(40), nullable=False)
    details = db.Column(db.String(200), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    actor = db.relationship(User, foreign_keys=[actor_id])
    target = db.relationship(User, foreign_keys=[target_id])


def is_deactivated(user_id):
    return db.session.get(DeactivatedAccount, user_id) is not None


def record_audit(action, target=None, details="", actor=None):
    """Add one line to the audit log (saved with the next commit)."""
    db.session.add(AuditLog(action=action, details=details[:200],
                            actor_id=actor.id if actor is not None else None,
                            target_id=target.id if target is not None else None))


class Setting(db.Model):
    """Simple on/off switches that admins control (e.g. auto-assignment)."""
    key = db.Column(db.String(40), primary_key=True)
    value = db.Column(db.String(40), nullable=False)


def get_setting(key, default="off"):
    row = db.session.get(Setting, key)
    return row.value if row is not None else default


def set_setting(key, value):
    row = db.session.get(Setting, key)
    if row is None:
        db.session.add(Setting(key=key, value=value))
    else:
        row.value = value