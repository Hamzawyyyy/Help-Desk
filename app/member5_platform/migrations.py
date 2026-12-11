"""Member 5 — database migrations.

`flask --app run init-db` can only ADD NEW TABLES. It cannot change a table
that already exists (add a column, add an index, fill in a value), so a real
database with real data would be stuck. Migrations solve that:

    flask --app run db-status     which migrations are applied / pending
    flask --app run db-upgrade    apply every pending migration, in order

db-upgrade first creates any NEW tables (like init-db), then runs each pending
migration once. The ones already applied are remembered in the
`schema_migration` table, so running db-upgrade again is always safe.

A feature that only adds new tables needs no migration. A feature that changes
a table that already exists (new column, index, data fix) needs one.

How to add a migration (for example a new column on an existing table):

    @migration("0005_ticket_department", "Add ticket.department_id")
    def ticket_department(conn):
        add_column(conn, "ticket", "department_id", "INTEGER REFERENCES department (id)")

Rules: never change or delete a migration that is already on main; give the
new one the next number; use the helpers below so it can run twice safely.
"""
from dataclasses import dataclass
from typing import Callable
import click
from flask.cli import with_appcontext
from sqlalchemy import inspect, text
from app import db
from app.models import utc_now


class SchemaMigration(db.Model):
    """One row per migration that has been applied to this database."""
    __tablename__ = "schema_migration"
    id = db.Column(db.String(80), primary_key=True)
    description = db.Column(db.String(200), nullable=False, default="")
    applied_at = db.Column(db.DateTime, nullable=False, default=utc_now)


@dataclass(frozen=True)
class Migration:
    id: str
    description: str
    run: Callable


MIGRATIONS = []


def migration(migration_id, description):
    """Register a function as the next migration."""
    def register(function):
        if any(m.id == migration_id for m in MIGRATIONS):
            raise ValueError(f"Migration {migration_id} is defined twice.")
        MIGRATIONS.append(Migration(migration_id, description, function))
        return function
    return register


# ---- helpers that are safe to run twice --------------------------------------

def table_exists(conn, table):
    return inspect(conn).has_table(table)


def column_exists(conn, table, column):
    return table_exists(conn, table) and column in {c["name"] for c in inspect(conn).get_columns(table)}


def add_column(conn, table, column, definition):
    """ALTER TABLE ... ADD COLUMN, only if the column is not there yet."""
    if table_exists(conn, table) and not column_exists(conn, table, column):
        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{column}" {definition}'))


def create_index(conn, name, table, *columns):
    names = ", ".join(f'"{column}"' for column in columns)
    conn.execute(text(f'CREATE INDEX IF NOT EXISTS "{name}" ON "{table}" ({names})'))


# ---- the migrations ------------------------------------------------------------

@migration("0001_baseline", "Create every table the app defines that does not exist yet")
def baseline(conn):
    db.metadata.create_all(conn)


@migration("0002_ticket_indexes", "Indexes that speed up ticket lists, the SLA board and reports")
def ticket_indexes(conn):
    create_index(conn, "ix_ticket_status", "ticket", "status")
    create_index(conn, "ix_ticket_created_at", "ticket", "created_at")
    create_index(conn, "ix_ticket_creator_id", "ticket", "creator_id")
    create_index(conn, "ix_ticket_assigned_to_id", "ticket", "assigned_to_id")


@migration("0003_booking_approval", "Rooms that need approval, and who decided on each booking")
def booking_approval(conn):
    add_column(conn, "room", "needs_approval", "BOOLEAN NOT NULL DEFAULT 0")
    add_column(conn, "booking", "decided_by_id", "INTEGER REFERENCES user (id)")
    add_column(conn, "booking", "decided_at", "DATETIME")
    add_column(conn, "booking", "decision_note", "VARCHAR(200) NOT NULL DEFAULT ''")
    if table_exists(conn, "room"):
        conn.execute(text("UPDATE room SET needs_approval = 1 WHERE kind = 'lab'"))   # labs need approval    


@migration("0004_department_details", "Departments get a description and an icon for the home page")
def department_details(conn):
    add_column(conn, "department", "description", "VARCHAR(200) NOT NULL DEFAULT ''")
    add_column(conn, "department", "icon", "VARCHAR(8) NOT NULL DEFAULT '🏫'")
    known = {
        "IT Services": ("💻", "Wi-Fi, university accounts, lab computers, printers and software."),
        "Facilities": ("🛠️", "Broken furniture, air conditioning, lighting, cleaning and room repairs."),
        "Library": ("📚", "Borrowing, study rooms, e-resources and library account issues."),
        "Student Affairs": ("🎓", "ID cards, certificates, activities and general student questions."),
    }
    if table_exists(conn, "department"):
        for name, (icon, description) in known.items():
            conn.execute(text("UPDATE department SET icon = :icon, description = :description "
                              "WHERE name = :name AND description = ''"),
                         {"icon": icon, "description": description, "name": name})


@migration("0005_ticket_department", "Connect tickets to departments and campus locations")
def ticket_department(conn):
    add_column(conn, "ticket", "department_id", "INTEGER REFERENCES department (id)")
    add_column(conn, "ticket", "building", "VARCHAR(80) NOT NULL DEFAULT ''")
    add_column(conn, "ticket", "room_id", "INTEGER REFERENCES room (id)")
    create_index(conn, "ix_ticket_department_id", "ticket", "department_id")


@migration("0006_ticket_request_type", "Add optional department-specific ticket request type")
def ticket_request_type(conn):
    add_column(conn, "ticket", "request_type_id", "INTEGER REFERENCES request_type (id)")
    create_index(conn, "ix_ticket_request_type_id", "ticket", "request_type_id")


# ---- running them -------------------------------------------------------------------

def applied_ids():
    SchemaMigration.__table__.create(db.engine, checkfirst=True)
    db.session.remove()
    return set(db.session.scalars(db.select(SchemaMigration.id)))


def pending():
    done = applied_ids()
    return [m for m in MIGRATIONS if m.id not in done]


def upgrade():
    """Create new tables, then apply every pending migration in order.

    Returns the ids of the migrations that were applied."""
    db.metadata.create_all(db.engine)            # new tables from any member's feature
    applied = []
    for item in pending():
        with db.engine.begin() as conn:          # the migration and its record are saved together
            item.run(conn)
            conn.execute(SchemaMigration.__table__.insert().values(
                id=item.id, description=item.description, applied_at=utc_now()))
        applied.append(item.id)
    return applied


@click.command("db-upgrade")
@with_appcontext
def db_upgrade_command():
    """Apply all pending database migrations (safe to run again)."""
    applied = upgrade()
    for migration_id in applied:
        click.echo(f"Applied {migration_id}")
    click.echo(f"{len(applied)} migration(s) applied." if applied else "Database is up to date.")


@click.command("db-status")
@with_appcontext
def db_status_command():
    """Show which migrations are applied and which are pending."""
    done = applied_ids()
    for item in MIGRATIONS:
        mark = "applied" if item.id in done else "PENDING"
        click.echo(f"[{mark:7}] {item.id} — {item.description}")