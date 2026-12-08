"""Member 2 — command-line helpers for local demos.

    flask --app run seed-demo              create/reset the demo accounts
    flask --app run set-role EMAIL ROLE    give an existing account a role
"""
import click
from flask.cli import with_appcontext
from app import db
from app.models import User
from .permissions import ROLES
from .models import Department, profile_for

DEMO_ACCOUNTS = (
    ("admin", "admin@demo.test", "admin"),
    ("support", "support@demo.test", "support"),
    ("user1", "user1@demo.test", "user"),
    ("user2", "user2@demo.test", "user"),
)


@click.command("seed-demo")
@with_appcontext
@click.option("--password", prompt="Password for all demo accounts", hide_input=True,
              confirmation_prompt=True, help="Password given to every demo account.")
def seed_demo(password):
    """Create or reset local demo accounts (one admin, one support agent, two users)."""
    if not 8 <= len(password) <= 128:
        raise click.BadParameter("Password must contain 8-128 characters.", param_hint="--password")
    for username, email, role in DEMO_ACCOUNTS:
        user = db.session.scalar(db.select(User).where(User.email == email))
        created = user is None
        if created:
            user = User(username=username, email=email)
            db.session.add(user)
        user.role = role
        user.set_password(password)
        click.echo(f"{'Created' if created else 'Reset'} {email} ({role})")
    db.session.commit()
    click.echo("Demo accounts ready. Use them only on your local demo database.")


@click.command("set-role")
@with_appcontext
@click.argument("email")
@click.argument("role", type=click.Choice(ROLES))
def set_role(email, role):
    """Give an existing account the user, support or admin role."""
    user = db.session.scalar(db.select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise click.ClickException(f"No account with email {email}.")
    user.role = role
    db.session.commit()
    click.echo(f"{user.username} is now {role}.")

CAMPUS_DEPARTMENTS = {
    "IT Services": ("💻", "Wi-Fi, university accounts, lab computers, printers and software."),
    "Facilities": ("🛠️", "Broken furniture, air conditioning, lighting, cleaning and room repairs."),
    "Library": ("📚", "Borrowing, study rooms, e-resources and library account issues."),
    "Student Affairs": ("🎓", "ID cards, certificates, activities and general student questions."),
}
DEMO_PROFILES = {
    "admin@demo.test": ("staff", "IT Services"),
    "support@demo.test": ("staff", "IT Services"),
    "user1@demo.test": ("student", "Student Affairs"),
    "user2@demo.test": ("staff", "Library"),
}


@click.command("seed-campus")
@with_appcontext
def seed_campus():
    """Create the campus departments and give the demo accounts campus profiles."""
    departments = {}
    for name, (icon, description) in CAMPUS_DEPARTMENTS.items():
        department = db.session.scalar(db.select(Department).where(Department.name == name))
        if department is None:
            department = Department(name=name, icon=icon, description=description)
            db.session.add(department)
            click.echo(f"Created department {name}")
        elif not department.description:          # fill in details an admin has not written yet
            department.icon, department.description = icon, description
        departments[name] = department
    db.session.flush()
    for email, (user_type, department_name) in DEMO_PROFILES.items():
        user = db.session.scalar(db.select(User).where(User.email == email))
        if user is None:
            continue
        profile = profile_for(user)
        profile.user_type = user_type
        profile.department = departments[department_name]
        click.echo(f"Profile ready for {email} ({user_type}, {department_name})")
    db.session.commit()
    click.echo("Campus data ready.")    