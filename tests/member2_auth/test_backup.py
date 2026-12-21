"""Member 2 - tests for the verified database backup commands."""
from datetime import datetime, timedelta, timezone

import pytest
from click import ClickException

from app import db
from app.models import User
from app.member2_auth.backup import make_backup, verify_backup


def add_users(app, count, prefix="backup"):
    with app.app_context():
        for number in range(count):
            user = User(username=f"{prefix}{number}", email=f"{prefix}{number}@example.com")
            user.set_password("password123")
            db.session.add(user)
        db.session.commit()


def test_backup_copies_the_data_and_passes_the_integrity_check(app, tmp_path):
    add_users(app, 3)
    with app.app_context():
        target, counts = make_backup(tmp_path / "backups")
    assert target.exists() and target.name.startswith("helpdesk-")
    assert counts["user"] == 3 and counts["ticket"] == 0


def test_backup_command_reports_the_file_and_row_counts(app, tmp_path):
    add_users(app, 2)
    result = app.test_cli_runner().invoke(args=["db-backup", "--to", str(tmp_path / "out")])
    assert result.exit_code == 0, result.output
    assert "Backup written:" in result.output
    assert "Integrity check: ok. Rows: user: 2" in result.output
    assert len(list((tmp_path / "out").glob("helpdesk-*.db"))) == 1


def test_default_folder_is_next_to_the_database(app, tmp_path):
    result = app.test_cli_runner().invoke(args=["db-backup"])
    assert result.exit_code == 0, result.output
    assert len(list((tmp_path / "backups").glob("helpdesk-*.db"))) == 1


def test_only_the_newest_backups_are_kept(app, tmp_path):
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    with app.app_context():
        for day in range(5):
            make_backup(tmp_path / "b", keep=3, now=start + timedelta(days=day))
    names = sorted(path.name for path in (tmp_path / "b").glob("helpdesk-*.db"))
    assert names == ["helpdesk-20261203-000000.db", "helpdesk-20261204-000000.db",
                     "helpdesk-20261205-000000.db"]


def test_backup_is_independent_of_later_changes(app, tmp_path):
    add_users(app, 1)
    with app.app_context():
        target, _ = make_backup(tmp_path / "b")
    add_users(app, 4, prefix="later")         # changes made after the backup
    assert verify_backup(target)["user"] == 1


def test_verify_command_accepts_a_good_backup(app, tmp_path):
    with app.app_context():
        target, _ = make_backup(tmp_path / "b")
    result = app.test_cli_runner().invoke(args=["db-verify-backup", str(target)])
    assert result.exit_code == 0 and "Integrity check: ok" in result.output


def test_verify_rejects_a_file_that_is_not_a_database(tmp_path):
    broken = tmp_path / "broken.db"
    broken.write_bytes(b"this is not a database" * 100)
    with pytest.raises(ClickException, match="not a readable SQLite database"):
        verify_backup(broken)


def test_verify_rejects_a_sqlite_file_that_is_not_campushub(tmp_path):
    import sqlite3
    other = tmp_path / "other.db"
    conn = sqlite3.connect(other)
    conn.execute("CREATE TABLE notes (id INTEGER)")
    conn.close()
    with pytest.raises(ClickException, match="not a CampusHub database"):
        verify_backup(other)


def test_backup_refuses_a_database_that_is_not_a_file(tmp_path):
    from app import create_app
    memory_app = create_app({"TESTING": True, "SECRET_KEY": "test",
                             "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with memory_app.app_context(), pytest.raises(ClickException, match="SQLite database file"):
        make_backup(tmp_path / "b")