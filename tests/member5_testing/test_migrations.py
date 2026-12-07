"""Member 5 — tests for the database migrations."""
import pytest
from sqlalchemy import inspect, text
from app import db
from app.models import Ticket, User
from app.member5_platform import migrations
from app.member5_platform.migrations import (MIGRATIONS, SchemaMigration, add_column, column_exists,
                                             create_index, upgrade)


def table_names(app):
    with app.app_context():
        return set(inspect(db.engine).get_table_names())


def index_names(app, table):
    with app.app_context():
        return {index["name"] for index in inspect(db.engine).get_indexes(table)}


def test_empty_database_is_built_by_migrations(app):
    with app.app_context():
        db.drop_all()
    assert "ticket" not in table_names(app)
    with app.app_context():
        assert upgrade() == [m.id for m in MIGRATIONS]
    assert {"user", "ticket", "comment", "notification", "schema_migration"} <= table_names(app)
    assert "ix_ticket_status" in index_names(app, "ticket")


def test_upgrade_runs_each_migration_once(app):
    with app.app_context():
        first = upgrade()
        assert first == [m.id for m in MIGRATIONS]
        assert upgrade() == []
        assert db.session.query(SchemaMigration).count() == len(MIGRATIONS)


def test_new_tables_are_created_after_baseline(app):
    with app.app_context():
        upgrade()
        db.metadata.tables["notification"].drop(db.engine)       # pretend a later feature adds it
        assert upgrade() == []
    assert "notification" in table_names(app)


def test_existing_data_is_kept(app):
    with app.app_context():
        user = User(username="kept", email="kept@example.test", role="user")
        user.set_password("test-password")
        db.session.add(user)
        db.session.flush()
        db.session.add(Ticket(title="Old ticket", description="d", category="General",
                              priority="Low", creator_id=user.id))
        db.session.commit()
        upgrade()
        db.session.remove()
        assert db.session.scalar(db.select(Ticket.title)) == "Old ticket"


def test_add_column_and_index_helpers_are_safe_to_repeat(app):
    with app.app_context():
        with db.engine.begin() as conn:
            conn.execute(text('CREATE TABLE "gadget" (id INTEGER PRIMARY KEY)'))
            for _ in range(2):
                add_column(conn, "gadget", "colour", "VARCHAR(20) NOT NULL DEFAULT 'blue'")
                create_index(conn, "ix_gadget_colour", "gadget", "colour")
            add_column(conn, "no_such_table", "x", "INTEGER")       # missing table: nothing happens
            assert column_exists(conn, "gadget", "colour")
            assert not column_exists(conn, "no_such_table", "x")
            conn.execute(text('INSERT INTO "gadget" (id) VALUES (1)'))
            assert conn.execute(text('SELECT colour FROM "gadget"')).scalar() == "blue"
    assert "ix_gadget_colour" in index_names(app, "gadget")


def test_failed_migration_is_not_recorded_and_stops(app, monkeypatch):
    def broken(conn):
        raise RuntimeError("boom")
    extra = [migrations.Migration("9998_broken", "fails", broken),
             migrations.Migration("9999_after", "never reached", lambda conn: None)]
    monkeypatch.setattr(migrations, "MIGRATIONS", MIGRATIONS + extra)
    with app.app_context():
        with pytest.raises(RuntimeError):
            upgrade()
        done = {row for row in db.session.scalars(db.select(SchemaMigration.id))}
        assert "9998_broken" not in done and "9999_after" not in done
        assert {m.id for m in MIGRATIONS} <= done                # the good ones before it were saved


def test_duplicate_migration_ids_are_refused(monkeypatch):
    monkeypatch.setattr(migrations, "MIGRATIONS", list(MIGRATIONS))
    with pytest.raises(ValueError, match="defined twice"):
        migrations.migration("0001_baseline", "again")(lambda conn: None)


def test_ids_are_unique_and_in_order():
    ids = [m.id for m in MIGRATIONS]
    assert len(ids) == len(set(ids)) and ids == sorted(ids)


def test_commands(app):
    runner = app.test_cli_runner()
    status = runner.invoke(args=["db-status"]).output
    assert "[PENDING] 0001_baseline" in status and "[PENDING] 0002_ticket_indexes" in status
    output = runner.invoke(args=["db-upgrade"]).output
    assert "Applied 0001_baseline" in output and f"{len(MIGRATIONS)} migration(s) applied." in output
    assert "Database is up to date." in runner.invoke(args=["db-upgrade"]).output
    assert "[applied] 0002_ticket_indexes" in runner.invoke(args=["db-status"]).output