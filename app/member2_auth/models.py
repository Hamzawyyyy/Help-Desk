"""Member 2 — database tables for campus people: departments and user profiles."""
from app import db
from app.models import User

USER_TYPES = ("student", "staff")


class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)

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