"""Private ticket attachments; filenames never select storage paths."""
from io import BytesIO
from pathlib import Path
import re
from uuid import uuid4
from flask import Blueprint, current_app, request, abort, redirect, url_for, flash, send_file
from flask_login import login_required, current_user
from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PyPdfError, DependencyError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.utils import secure_filename
from app import db
from app.models import Attachment
from .tickets import require_ticket_role, visible_ticket

attachments = Blueprint("ticket_attachments", __name__)
MAX_PIXELS = 20_000_000


def storage_root():
    root = Path(current_app.config["ATTACHMENT_ROOT"]).resolve()
    static = Path(current_app.static_folder).resolve()
    if root == static or static in root.parents:
        raise RuntimeError("Attachment storage must be outside the public static folder.")
    return root


def stored_path(row):
    if not re.fullmatch(r"[a-f0-9]{32}\.(png|jpg|pdf)", row.storage_key):
        abort(404)
    root = storage_root()
    path = (root / row.storage_key).resolve()
    if path.parent != root:
        abort(404)
    return path


def validated_file(file):
    original = file.filename or ""
    extension = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if extension not in ("png", "jpg", "jpeg", "pdf"):
        raise ValueError("Choose a PNG, JPEG or PDF file.")
    stem = secure_filename(original.rsplit(".", 1)[0]) or "attachment"
    name = stem[:140] + "." + extension
    limit = current_app.config["ATTACHMENT_MAX_BYTES"]
    payload = file.stream.read(limit + 1)
    if not payload or len(payload) > limit:
        raise ValueError("Files must be nonempty and at most 5 MiB.")
    if extension == "pdf":
        try:
            if not payload.startswith(b"%PDF-"):
                raise ValueError("Invalid PDF header")
            reader = PdfReader(BytesIO(payload), strict=True)
            if reader.is_encrypted or not 1 <= len(reader.pages) <= 200:
                raise ValueError("Unsupported PDF")
        except (PyPdfError, DependencyError, ValueError, TypeError, KeyError, RecursionError, NotImplementedError) as error:
            raise ValueError("Choose a valid, unencrypted PDF with 1-200 pages.") from error
        return name, payload, "application/pdf", "pdf"
    expected = "PNG" if extension == "png" else "JPEG"
    try:
        with Image.open(BytesIO(payload)) as image:
            if image.format != expected or image.width * image.height > MAX_PIXELS:
                raise ValueError("Invalid image format or dimensions")
            image.verify()
        with Image.open(BytesIO(payload)) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            mode = "RGBA" if expected == "PNG" else "RGB"
            clean = Image.new(mode, image.size)
            clean.paste(image.convert(mode))
            result = BytesIO()
            clean.save(result, format=expected)
            normalized = result.getvalue()
        if len(normalized) > limit:
            raise ValueError("Image is too large after normalization")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError("Choose a valid PNG/JPEG image up to 20 megapixels and 5 MiB.") from error
    return name, normalized, "image/png" if expected == "PNG" else "image/jpeg", "png" if expected == "PNG" else "jpg"


def attachment_for_view(attachment_id):
    require_ticket_role()
    if attachment_id > 9223372036854775807:
        abort(404)
    row = db.get_or_404(Attachment, attachment_id)
    visible_ticket(row.ticket_id)
    return row


@attachments.post("/tickets/<int:ticket_id>/attachments")
@login_required
def upload(ticket_id):
    require_ticket_role()
    ticket = visible_ticket(ticket_id)
    file = request.files.get("file")
    if file is None:
        flash("Choose a file to attach.", "danger")
        return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))
    try:
        filename, payload, content_type, extension = validated_file(file)
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))
    root = storage_root()
    key = uuid4().hex + "." + extension
    path = root / key
    created = False
    try:
        # SQLite serializes uploads so simultaneous requests cannot exceed the count limit.
        db.session.execute(text("BEGIN IMMEDIATE"))
        count = db.session.scalar(db.select(db.func.count(Attachment.id)).where(Attachment.ticket_id == ticket.id))
        if count >= current_app.config["ATTACHMENT_MAX_FILES"]:
            db.session.rollback()
            flash("This ticket has reached its attachment limit. Remove an old attachment first.", "danger")
            return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
        root.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            created = True
            stream.write(payload)
        db.session.add(Attachment(ticket_id=ticket_id, uploader_id=current_user.id,
                                  filename=filename, storage_key=key,
                                  content_type=content_type, size_bytes=len(payload)))
        db.session.commit()
    except (OSError, SQLAlchemyError):
        db.session.rollback()
        if created:
            path.unlink(missing_ok=True)
        current_app.logger.exception("Attachment upload failed")
        abort(500, description="The attachment could not be saved.")
    flash("Attachment uploaded.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))


def serve(row, preview=False):
    path = stored_path(row)
    if not path.is_file():
        abort(404)
    if preview and row.content_type not in ("image/png", "image/jpeg"):
        abort(404)
    try:
        response = send_file(path, mimetype=row.content_type, as_attachment=not preview,
                             download_name=row.filename, conditional=False, etag=False, max_age=0)
    except FileNotFoundError:
        abort(404)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
    return response


@attachments.get("/attachments/<int:attachment_id>/download")
@login_required
def download(attachment_id):
    return serve(attachment_for_view(attachment_id))


@attachments.get("/attachments/<int:attachment_id>/preview")
@login_required
def preview(attachment_id):
    return serve(attachment_for_view(attachment_id), preview=True)


@attachments.post("/attachments/<int:attachment_id>/delete")
@login_required
def delete(attachment_id):
    row = attachment_for_view(attachment_id)
    if current_user.role != "admin" and row.uploader_id != current_user.id:
        abort(403)
    ticket_id = row.ticket_id
    path = stored_path(row)
    db.session.delete(row)
    db.session.commit()
    try:
        path.unlink(missing_ok=True)
    except OSError:
        # Metadata is gone, so a leftover file cannot be downloaded through the app.
        current_app.logger.exception("Removed attachment metadata but could not remove its file")
    flash("Attachment removed.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket_id))
