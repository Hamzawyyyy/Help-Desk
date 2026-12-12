from io import BytesIO
from pathlib import Path
import os
import re
import struct
import zlib
import pytest
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy.exc import SQLAlchemyError
from app import db
from app.models import Ticket, Attachment
from conftest import post_form
from test_tickets import users, login


@pytest.fixture(autouse=True)
def private_storage(app, tmp_path):
    app.config["ATTACHMENT_ROOT"] = str(tmp_path / "uploads")


@pytest.fixture
def ticket_id(app, users):
    with app.app_context():
        ticket=Ticket(title="With attachments",description="d",category="General",priority="Low",creator_id=users["owner"])
        db.session.add(ticket);db.session.commit()
        return ticket.id


def image_bytes(format="PNG"):
    result=BytesIO();Image.new("RGB",(3,3),"blue").save(result,format=format)
    return result.getvalue()


def pdf_bytes(encrypted=False):
    writer=PdfWriter();writer.add_blank_page(width=72,height=72)
    if encrypted: writer.encrypt("test-password")
    result=BytesIO();writer.write(result);return result.getvalue()


def upload(client,ticket_id,payload=None,name="picture.png"):
    client.get("/auth/login")
    with client.session_transaction() as session: token=session["csrf_token"]
    return client.post(f"/tickets/{ticket_id}/attachments",data={"csrf_token":token,"file":(BytesIO(image_bytes() if payload is None else payload),name)},content_type="multipart/form-data")


def rows(app):
    with app.app_context():
        return [(x.id,x.filename,x.storage_key,x.content_type,x.size_bytes,x.uploader_id)
                for x in db.session.scalars(db.select(Attachment).order_by(Attachment.id))]


@pytest.mark.parametrize("extension,format",[("png","PNG"),("jpg","JPEG"),("jpeg","JPEG")])
def test_images_upload_preview_download_and_delete(client,app,users,ticket_id,extension,format):
    login(client,"owner")
    response=upload(client,ticket_id,image_bytes(format),f"photo.{extension}")
    assert response.status_code==302
    row=rows(app)[0];path=Path(app.config["ATTACHMENT_ROOT"])/row[2]
    assert path.is_file() and row[5]==users["owner"]
    assert re.fullmatch(r"[a-f0-9]{32}\.(png|jpg)",row[2])
    with client.get(f"/attachments/{row[0]}/download") as download:
        assert download.status_code==200 and "attachment" in download.headers["Content-Disposition"]
        assert download.headers["X-Content-Type-Options"]=="nosniff"
        assert download.headers["Cache-Control"]=="private, no-store"
        with Image.open(BytesIO(download.data)) as image: assert image.size==(3,3)
    with client.get(f"/attachments/{row[0]}/preview") as preview:
        assert preview.status_code==200 and preview.content_type.startswith("image/")
    assert b"photo." in client.get(response.location).data
    assert post_form(client,f"/attachments/{row[0]}/delete").status_code==302
    assert rows(app)==[] and not path.exists()


def test_pdf_download_is_never_inline(client,app,users,ticket_id):
    login(client,"owner");upload(client,ticket_id,pdf_bytes(),"document.pdf")
    row=rows(app)[0]
    with client.get(f"/attachments/{row[0]}/download") as response:
        assert response.status_code==200 and response.content_type=="application/pdf"
        assert "attachment" in response.headers["Content-Disposition"]
        assert response.data.startswith(b"%PDF-")
    assert client.get(f"/attachments/{row[0]}/preview").status_code==404


@pytest.mark.parametrize("name,payload",[("bad.png",b"<script>alert(1)</script>"),("bad.jpg",b"%PDF-1.4"),("bad.pdf",b"%PDF-1.4\nnot-a-pdf\n%%EOF"),("file.svg",b"<svg/>"),("file.exe",b"MZ"),("empty.png",b""),("wrong.jpg",image_bytes())])
def test_invalid_formats_are_not_saved(client,app,users,ticket_id,name,payload):
    login(client,"owner");response=upload(client,ticket_id,payload,name)
    assert response.status_code==302 and rows(app)==[]
    assert not list(Path(app.config["ATTACHMENT_ROOT"]).glob("*"))


def test_encrypted_pdf_and_huge_image_dimensions_rejected(client,app,users,ticket_id):
    login(client,"owner")
    upload(client,ticket_id,pdf_bytes(True),"encrypted.pdf")
    original=bytearray(image_bytes());original[16:24]=struct.pack(">II",5000,5000)
    original[29:33]=struct.pack(">I",zlib.crc32(original[12:29]) & 0xffffffff)
    upload(client,ticket_id,bytes(original),"huge.png")
    assert rows(app)==[]


def test_private_ticket_and_attachment_access(client,app,users,ticket_id):
    login(client,"owner");upload(client,ticket_id);attachment_id=rows(app)[0][0]
    post_form(client,"/auth/logout");login(client,"other")
    assert upload(client,ticket_id).status_code==404
    for action in ("download","preview"):
        assert client.get(f"/attachments/{attachment_id}/{action}").status_code==404
    assert post_form(client,f"/attachments/{attachment_id}/delete").status_code==404
    assert len(rows(app))==1


@pytest.mark.parametrize("actor",["agent","admin"])
def test_staff_can_upload_and_view(client,app,users,ticket_id,actor):
    login(client,actor);assert upload(client,ticket_id).status_code==302
    attachment_id=rows(app)[0][0]
    with client.get(f"/attachments/{attachment_id}/download") as response: assert response.status_code==200


def test_only_uploader_or_admin_may_delete(client,app,users,ticket_id):
    login(client,"agent");upload(client,ticket_id);attachment_id=rows(app)[0][0]
    post_form(client,"/auth/logout");login(client,"owner")
    assert post_form(client,f"/attachments/{attachment_id}/delete").status_code==403
    post_form(client,"/auth/logout");login(client,"admin")
    assert post_form(client,f"/attachments/{attachment_id}/delete").status_code==302
    assert rows(app)==[]


def test_authentication_unknown_roles_and_csrf(client,app,users,ticket_id):
    assert upload(client,ticket_id).status_code==302
    login(client,"unknown");assert upload(client,ticket_id).status_code==403
    post_form(client,"/auth/logout");login(client,"owner")
    assert client.post(f"/tickets/{ticket_id}/attachments",data={"file":(BytesIO(image_bytes()),"image.png")}).status_code==400
    upload(client,ticket_id);attachment_id=rows(app)[0][0]
    assert client.post(f"/attachments/{attachment_id}/delete").status_code==400
    post_form(client,"/auth/logout")
    assert client.get(f"/attachments/{attachment_id}/download").status_code==302


def test_size_limits_and_valid_file_over_old_one_mib_limit(client,app,users,ticket_id):
    login(client,"owner")
    image=Image.frombytes("RGB",(700,700),os.urandom(700*700*3));result=BytesIO();image.save(result,format="PNG")
    payload=result.getvalue();assert len(payload)>1024*1024
    assert upload(client,ticket_id,payload).status_code==302
    assert len(rows(app))==1
    assert upload(client,ticket_id,b"x"*(5*1024*1024+1),"large.pdf").status_code==302
    assert upload(client,ticket_id,b"x"*(6*1024*1024),"huge.pdf").status_code==413
    assert len(rows(app))==1


def test_count_limit_and_missing_file(client,app,users,ticket_id):
    app.config["ATTACHMENT_MAX_FILES"]=1
    login(client,"owner")
    assert post_form(client,f"/tickets/{ticket_id}/attachments").status_code==302
    upload(client,ticket_id);upload(client,ticket_id)
    assert len(rows(app))==1
    assert len(list(Path(app.config["ATTACHMENT_ROOT"]).glob("*")))==1


def test_filenames_cannot_choose_paths(client,app,users,ticket_id):
    login(client,"owner");upload(client,ticket_id,name="../../escape.png")
    row=rows(app)[0]
    assert "/" not in row[1] and ".." not in row[1] and row[2]!=row[1]
    assert not (Path(app.config["ATTACHMENT_ROOT"]).parent/"escape.png").exists()
    with app.app_context():
        db.session.get(Attachment,row[0]).storage_key="../escape.png";db.session.commit()
    assert client.get(f"/attachments/{row[0]}/download").status_code==404


def test_failed_commit_cleans_up_file(client,app,users,ticket_id,monkeypatch):
    login(client,"owner")
    def fail(): raise SQLAlchemyError("simulated failure")
    monkeypatch.setattr(db.session,"commit",fail)
    assert upload(client,ticket_id).status_code==500
    assert rows(app)==[] and not list(Path(app.config["ATTACHMENT_ROOT"]).glob("*"))


def test_missing_storage_and_ids_return_404(client,app,users,ticket_id):
    login(client,"owner");upload(client,ticket_id);row=rows(app)[0]
    (Path(app.config["ATTACHMENT_ROOT"])/row[2]).unlink()
    assert client.get(f"/attachments/{row[0]}/download").status_code==404
    assert client.get("/attachments/999999/download").status_code==404
    assert client.get('/attachments/'+('9'*100)+'/download').status_code==404
    assert upload(client,999999).status_code==404


@pytest.mark.parametrize("failure", ["dependency", "unsupported"])
def test_pdf_parser_support_errors_are_validation_errors(client,app,users,ticket_id,monkeypatch,failure):
    from pypdf.errors import DependencyError
    import app.routes.attachments as module
    def cannot_read(*args,**kwargs):
        if failure == "dependency":
            raise DependencyError("optional encryption backend unavailable")
        raise NotImplementedError("unsupported PDF filter")
    monkeypatch.setattr(module,"PdfReader",cannot_read)
    login(client,"owner")
    assert upload(client,ticket_id,pdf_bytes(),"unsupported.pdf").status_code==302
    assert rows(app)==[]


def test_non_latin_filename_keeps_valid_extension(client,app,users,ticket_id):
    login(client,"owner")
    assert upload(client,ticket_id,name="صورة.png").status_code==302
    assert len(rows(app))==1 and rows(app)[0][1]=="attachment.png"
