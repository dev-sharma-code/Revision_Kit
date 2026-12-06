"""Parse supported documents into ordered source units; never silently truncate."""
import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

MAX_BYTES = 12 * 1024 * 1024
MAX_TEXT = 220_000
SUPPORTED = {".pdf", ".docx", ".ppt", ".pptx", ".txt"}

def clean(s):
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s.replace("\r\n", "\n").replace("\r", "\n"))).strip()

def office_guard(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 3000 or sum(x.file_size for x in entries) > 100 * 1024 * 1024:
            raise ValueError("The Office document expands beyond the permitted size.")

def convert_ppt(data):
    exe = os.getenv("SOFFICE") or shutil.which("soffice")
    mac = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    exe = exe or (mac if os.path.exists(mac) else None)
    if not exe:
        raise ValueError("For legacy .ppt files, install LibreOffice or save the file as .pptx and upload that.")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        src = root / "lecture.ppt"
        src.write_bytes(data)
        profile = root / "profile" / "user"
        profile.mkdir(parents=True)
        (profile / "registrymodifications.xcu").write_text(
            '<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>')
        subprocess.run([exe, "-env:UserInstallation=" + (root / "profile").as_uri(), "--headless",
                        "--convert-to", "pptx", "--outdir", folder, str(src)],
                       check=True, timeout=35, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return (root / "lecture.pptx").read_bytes()

def text_units(value, label="Text section"):
    blocks = re.split(r"\n\s*\n", clean(value))
    units = []
    for i, block in enumerate(blocks, 1):
        lines = block.strip().splitlines()
        if not lines:
            continue
        heading = lines[0].strip()
        if len(lines) > 1 and 1 <= len(heading.split()) <= 12 and not re.search(r"[.!?;]$", heading):
            units.append((f"{label} {i} · {heading[:70]}", block))
        elif len(lines) == 1 and i == 1 and len(heading.split()) <= 12 and len(blocks) > 1 and not re.search(r"[.!?;]$", heading):
            units.append((f"{label} {i}",block))
        else:
            units.append((f"{label} {i}",block))
    return units

def slide_text(shapes):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from slide_text(sh.shapes)
        if sh.has_text_frame:
            yield sh.text
        if sh.has_table:
            for row in sh.table.rows:
                yield " | ".join(cell.text for cell in row.cells)

def extract(name, data):
    suffix = Path(name).suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError("Choose a PDF, DOCX, PPT, PPTX, or TXT file.")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("The file is empty or exceeds 12 MB.")
    buf = io.BytesIO(data)
    if suffix == ".txt":
        return text_units(data.decode("utf-8-sig")), []
    if suffix == ".pdf":
        from pypdf import PdfReader
        pdf = PdfReader(buf)
        if pdf.is_encrypted:
            raise ValueError("This PDF is password-protected. Upload an unlocked copy.")
        if len(pdf.pages) > 250:
            raise ValueError("PDF exceeds 250 pages. Split it into lecture-sized files.")
        rows = [(f"Page {i}", p.extract_text() or "") for i, p in enumerate(pdf.pages, 1)]
        missing = [label for label, s in rows if not s.strip()]
        return rows, (["No selectable text on: " + ", ".join(missing) + ". Image-only pages need OCR first."] if missing else [])
    if suffix == ".ppt":
        buf = io.BytesIO(convert_ppt(data))
    office_guard(buf.getvalue())
    if suffix == ".docx":
        from docx import Document
        from docx.text.paragraph import Paragraph
        doc = Document(buf)
        rows, parts, label = [], [], "Beginning of document"
        for item in doc.iter_inner_content():
            if isinstance(item, Paragraph):
                s = item.text.strip()
                if s and item.style and (item.style.name or "").startswith("Heading"):
                    if parts:
                        rows.append((label, "\n".join(parts)))
                    label, parts = s[:100], []
                if s:
                    parts.append(s)
            else:
                parts.extend(" | ".join(c.text for c in row.cells) for row in item.rows)
        if parts:
            rows.append((label, "\n".join(parts)))
        return rows, []
    from pptx import Presentation
    prs = Presentation(buf)
    return [(f"Slide {i}", "\n".join(slide_text(slide.shapes))) for i, slide in enumerate(prs.slides, 1)], []

def chunk(rows):
    rows = [(label, clean(value)) for label, value in rows if clean(value)]
    total = sum(len(value) for _, value in rows)
    if not total:
        raise ValueError("No readable text was found. For scans, run OCR first or paste the lecture text.")
    if total > MAX_TEXT:
        raise ValueError("Extracted text exceeds 220,000 characters. Split the lecture; no pages were silently skipped.")
    if len(" ".join(s for _, s in rows).split()) < 12:
        raise ValueError("Add at least 12 words of lecture content to create a useful kit.")
    out = []
    for label, value in rows:
        words = value.split()
        if len(words) <= 190:
            out.append({"id": len(out) + 1, "label": label, "text": value})
            continue
        for offset in range(0, len(words), 190):
            start = max(0, offset - 30) if offset else 0
            out.append({"id": len(out) + 1, "label": label, "text": " ".join(words[start:offset+190])})
    if len(out) > 500:
        raise ValueError("Too many source sections. Split the lecture and try again.")
    return out, total
