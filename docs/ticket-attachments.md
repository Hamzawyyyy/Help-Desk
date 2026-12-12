# Private ticket attachments

The ticket details page accepts one PNG, JPEG or PDF at a time, up to 5 MiB per
file and 20 files per ticket. The ticket owner, support agents and admins can
upload and read attachments using the same ticket visibility rules. Only the
uploader or an admin can remove a file. All POST actions require CSRF tokens.
Other users receive 404 for private tickets and their attachment URLs.

PNG/JPEG files are decoded, verified and re-encoded without metadata, limited
to 20 megapixels. The extension must agree with the decoded image format. PDFs
are structurally checked with pypdf, must be unencrypted and have 1-200 pages.
Images have authenticated previews; PDFs are always downloads. Responses disable
shared/browser caching and content-type sniffing. Original names are sanitized
for display; randomly generated storage names cannot be supplied by the client.

Install the updated runtime dependencies and create the new metadata table:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m flask --app run db-upgrade
```

Only a new Attachment table is added, so the existing migration runner creates
it without changing old numbered migrations or existing tickets. Flask 3.1+
provides a per-request size limit: upload requests allow the file limit plus
multipart overhead, while all other routes retain the existing 1 MiB limit.

Files default to `instance/attachments/`, which is ignored by Git and is outside
the public static directory. Production can set `ATTACHMENT_ROOT` to an absolute
private persistent directory. Never map this directory to a public web route.
Back up **both the SQLite database and this directory together**. On Azure,
Habiba must provide persistent storage for uploads as well as the database;
deploying source code alone must not replace or erase uploaded files.

Uploads serialize their count check in SQLite. A failed write/database commit
rolls back metadata and cleans up its newly written file. Removing an attachment
first removes its metadata; any OS-level cleanup failure is logged and cannot
make a leftover file publicly downloadable.

Demo: attach an image and PDF to your own ticket, preview the image and download
the PDF. Log in as another regular user and try the saved URLs (404). Support
can view/add files but cannot remove someone else's attachment; the uploader
and admins can remove them. Invalid, disguised, empty or oversized files are
rejected without a saved attachment.

Validator API references: [Flask request limits](https://flask.palletsprojects.com/en/stable/api/#flask.Request.max_content_length)
and [Pillow image verification](https://pillow.readthedocs.io/en/stable/reference/Image.html#PIL.Image.Image.verify).
