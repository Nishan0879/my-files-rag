"""Reads text out of files. It only opens files for reading and never changes them.

Each reader returns (pages, note):
  pages  a list of (page number or None, [(is_heading, text), ...])
  note   a warning for the user, or ""
"""
import csv
import io
import re

import docx
import pypdf
from docx.table import Table

# Old Nepali fonts: the letters look Nepali, but the stored text is English letters.
OLD_FONTS = re.compile(r"preeti|kantipur|sagarmatha|himali|himalb|fontasy|pcs ?nepali|ganess|navjeevan", re.I)
OLD_FONT_NOTE = "Some text uses an old Nepali font (like Preeti), so it cannot be searched."


class CannotRead(Exception):
    """The reason, in simple words, why a file cannot be used."""


def clean(text):
    # Remove characters that cannot be stored or shown.
    text = text.replace("\x00", "").encode("utf-8", "ignore").decode("utf-8")
    return " ".join(text.split())


def looks_like_heading(paragraph):
    """Many people make a heading with bold text only: short, and all bold."""
    runs = [r for r in paragraph.runs if r.text.strip()]
    text = paragraph.text.strip()
    return (bool(runs) and all(r.bold for r in runs)
            and len(text.split()) <= 12 and not text.endswith((".", ":", ",")))


def read_docx(data):
    document = docx.Document(io.BytesIO(data))
    blocks = []
    for item in document.iter_inner_content():
        if isinstance(item, Table):
            for row in item.rows:
                cells = []
                for cell in row.cells:     # merged cells repeat, so skip repeats
                    text = clean(cell.text)
                    if text and (not cells or cells[-1] != text):
                        cells.append(text)
                if cells:
                    blocks.append((False, " | ".join(cells)))
        else:
            text = clean(item.text)
            style = (item.style.name or "") if item.style else ""
            if text:
                heading = style.startswith(("Heading", "Title")) or looks_like_heading(item)
                blocks.append((heading, text))
    old = any(OLD_FONTS.search(f) for f in re.findall(r'w:ascii="([^"]+)"', document.element.xml))
    return [(None, blocks)], OLD_FONT_NOTE if old else ""


def pdf_fonts(page):
    try:
        fonts = page["/Resources"]["/Font"]
        return " ".join(str(fonts[name].get("/BaseFont", "")) for name in fonts)
    except Exception:                      # odd PDFs: the font check is only a bonus
        return ""


def read_pdf(data):
    reader = pypdf.PdfReader(io.BytesIO(data))
    if reader.is_encrypted and not reader.decrypt(""):
        raise CannotRead("This PDF is locked with a password.")
    pages, empty, old = [], [], False
    for number, page in enumerate(reader.pages, 1):
        lines = [clean(line) for line in (page.extract_text() or "").splitlines()]
        blocks = [(False, line) for line in lines if line]
        if blocks:
            pages.append((number, blocks))
            old = old or bool(OLD_FONTS.search(pdf_fonts(page)))
        else:
            empty.append(str(number))
    if not pages:
        raise CannotRead("No text found. It is probably a scan (a picture of a page).")
    notes = [OLD_FONT_NOTE] if old else []
    if empty:
        notes.append(f"No text on page {', '.join(empty)}. These pages may be scans or empty.")
    return pages, " ".join(notes)


def decode(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def read_text(data):
    blocks = [(False, clean(line)) for line in decode(data).splitlines() if clean(line)]
    return [(None, blocks)], ""


def read_markdown(data):
    blocks, in_code = [], False
    for line in decode(data).splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        title = None if in_code else re.match(r"#{1,6}\s+(.+)", line)
        text = clean(title[1].rstrip("#") if title else line)
        if text:
            blocks.append((bool(title), text))
    return [(None, blocks)], ""


def read_csv(data):
    text = decode(data)
    try:
        dialect = csv.Sniffer().sniff(text[:5000], ",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [[clean(c) for c in row] for row in csv.reader(io.StringIO(text, newline=""), dialect)]
    rows = [row for row in rows if any(row)]
    if len(rows) < 2:
        return [(None, [(False, " ".join(row)) for row in rows])], ""
    names = rows[0]
    blocks = []
    for row in rows[1:]:                   # repeat the column names in every row
        parts = [f"{names[i] if i < len(names) and names[i] else f'column {i + 1}'}: {value}"
                 for i, value in enumerate(row) if value]
        blocks.append((False, "; ".join(parts)))
    return [(None, blocks)], ""


READERS = {".pdf": read_pdf, ".docx": read_docx, ".txt": read_text, ".md": read_markdown, ".csv": read_csv}


def read(name, data):
    ending = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ending not in READERS:
        raise CannotRead(f"This file type ({ending or 'none'}) is not supported. Use PDF, DOCX, TXT, MD or CSV.")
    try:
        pages, note = READERS[ending](data)
    except CannotRead:
        raise
    except Exception as e:                 # one bad file must not stop the others
        raise CannotRead("The file is damaged or not a real " + ending[1:].upper() + " file.") from e
    if not any(blocks for _, blocks in pages):
        raise CannotRead("The file is empty or has no text.")
    return pages, note
