"""Member 2 — verified database backups for the live site.

    flask --app run db-backup                 back up the database next to it, in backups/
    flask --app run db-backup --keep 14       keep the newest 14 backups (default 7)
    flask --app run db-verify-backup FILE     check a backup file (for example a downloaded one)

The copy is made with SQLite's online backup API, so it is safe while the site is
running. Every backup is opened read-only afterwards and checked with
PRAGMA integrity_check, and the number of accounts, tickets and bookings is printed.
"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import click
from flask.cli import with_appcontext

from app import db

COUNTED_TABLES = ("user", "ticket", "booking")
DEFAULT_KEEP = 7


def database_path():
    url = db.engine.url
    if url.get_backend_name() != "sqlite" or not url.database or url.database == ":memory:":
        raise click.ClickException("db-backup only works with a SQLite database file.")
    return Path(url.database).resolve()


def verify_backup(path):
    """Open the file read-only, check its integrity and count the main tables."""
    path = Path(path).resolve()
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        status = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if status != "ok":
            raise click.ClickException(f"Backup {path.name} failed the integrity check: {status}")
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "user" not in tables:
            raise click.ClickException(f"{path.name} is not a CampusHub database.")
        return {name: conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                for name in COUNTED_TABLES if name in tables}
    except sqlite3.DatabaseError as error:
        raise click.ClickException(f"{path.name} is not a readable SQLite database: {error}") from None
    finally:
        conn.close()


def make_backup(folder, keep=DEFAULT_KEEP, now=None):
    source = database_path()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%d-%H%M%S")
    target = folder / f"helpdesk-{stamp}.db"
    db.session.remove()                       # nothing of ours is left half-written
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)                       # consistent copy, even while the site is running
    finally:
        dst.close()
        src.close()
    counts = verify_backup(target)
    for old in sorted(folder.glob("helpdesk-*.db"))[:-keep]:
        old.unlink()                          # keep only the newest backups
    return target, counts


def describe(counts):
    return ", ".join(f"{name}: {count}" for name, count in counts.items())


@click.command("db-backup")
@click.option("--to", "folder", type=click.Path(file_okay=False),
              help="Folder for the backups (default: backups/ next to the database).")
@click.option("--keep", type=click.IntRange(1, 100), default=DEFAULT_KEEP, show_default=True,
              help="How many backups to keep.")
@with_appcontext
def db_backup_command(folder, keep):
    """Back up the database and check the copy."""
    target, counts = make_backup(folder or database_path().parent / "backups", keep)
    click.echo(f"Backup written: {target}")
    click.echo(f"Integrity check: ok. Rows: {describe(counts)}")


@click.command("db-verify-backup")
@click.argument("path", type=click.Path(exists=True, dir_okay=False))
def db_verify_backup_command(path):
    """Check that a backup file is complete and readable."""
    counts = verify_backup(path)
    click.echo(f"Integrity check: ok. Rows: {describe(counts)}")