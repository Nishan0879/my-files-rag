"""Keeps the index the same as the my_files folder.

Use: python ingest.py
"""
import hashlib
import sqlite3
import sys
from dataclasses import dataclass

import config
import ollama
import readers


@dataclass
class Piece:
    file: str
    page: int | None   # only PDFs have page numbers
    heading: str
    text: str


def cut(blocks, file, page=None, overlap=None):
    """Cut into pieces of about 300 words, at headings and paragraphs if possible."""
    size = config.CHUNK_WORDS
    overlap = config.OVERLAP_WORDS if overlap is None else overlap
    pieces, lines, heading, piece_heading = [], [], "", ""
    fresh = 0                              # words that are not overlap

    def count():
        return sum(len(line.split()) for line in lines)

    def save():
        if fresh:
            pieces.append(Piece(file, page, piece_heading, "\n".join(lines)))

    for is_heading, text in blocks:
        if is_heading:
            if count() >= size // 2:       # big enough: start a new piece here
                save()
                lines, fresh = [], 0
            heading = text
        words = text.split()
        step = size - overlap              # a very long paragraph is split
        for start in range(0, len(words), step):
            part = words[start:start + step]
            if fresh and count() + len(part) > size:
                save()
                tail = " ".join(lines).split()[-overlap:] if overlap else []
                lines, fresh = ([" ".join(tail)] if tail else []), 0
            if not fresh:
                piece_heading = heading
            lines.append(" ".join(part))
            fresh += len(part)
    save()
    return pieces


def open_db():
    """Open the index. If the search model or settings changed, start again."""
    config.DB_FILE.parent.mkdir(exist_ok=True)
    db = sqlite3.connect(config.DB_FILE, timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    want = f"{config.EMBED_MODEL} {config.CHUNK_WORDS} {config.OVERLAP_WORDS} {config.INDEX_VERSION}"
    have = db.execute("SELECT value FROM meta WHERE key = 'made_with'").fetchone()
    if not have or have[0] != want:
        # Mn and Mc keep Nepali vowel signs inside their words.
        db.executescript("""
            DROP TABLE IF EXISTS files;
            DROP TABLE IF EXISTS pieces;
            DROP TABLE IF EXISTS words;
            CREATE TABLE files (name TEXT PRIMARY KEY, state TEXT, pieces INTEGER, note TEXT);
            CREATE TABLE pieces (id INTEGER PRIMARY KEY, file TEXT, page INTEGER,
                                 heading TEXT, text TEXT, vector BLOB);
            CREATE VIRTUAL TABLE words USING fts5(
                text, tokenize = "unicode61 categories 'L* N* Co Mn Mc'");
        """)
        db.execute("INSERT OR REPLACE INTO meta VALUES ('made_with', ?)", (want,))
        db.commit()
    return db


def full_text(piece):
    """What is searched: the file name and heading help to find the piece."""
    return f"{piece.file}\n{piece.heading}\n{piece.text}"


def remove(db, name):
    db.execute("DELETE FROM words WHERE rowid IN (SELECT id FROM pieces WHERE file = ?)", (name,))
    db.execute("DELETE FROM pieces WHERE file = ?", (name,))
    db.execute("DELETE FROM files WHERE name = ?", (name,))


def store(db, name, state, pieces, note):
    # Do the slow part first, so a failure leaves the old version in place.
    vectors = ollama.embed([full_text(p) for p in pieces], config.DOC_PREFIX) if pieces else []
    with db:                               # all or nothing
        remove(db, name)
        for piece, vector in zip(pieces, vectors):
            row = db.execute("INSERT INTO pieces (file, page, heading, text, vector) VALUES (?,?,?,?,?)",
                             (name, piece.page, piece.heading, piece.text, vector.tobytes()))
            db.execute("INSERT INTO words (rowid, text) VALUES (?, ?)", (row.lastrowid, full_text(piece)))
        db.execute("INSERT INTO files VALUES (?,?,?,?)", (name, state, len(pieces), note))


def list_files():
    for path in sorted(config.FILES_DIR.rglob("*")):
        # Skip hidden files and the temporary files that Word makes.
        hidden = path.name.startswith(("~$", ".")) or path.name.lower() in ("desktop.ini", "thumbs.db")
        if path.is_file() and not hidden:
            yield path.relative_to(config.FILES_DIR).as_posix(), path


def update(say=print):
    """Read new and changed files, and forget deleted ones."""
    if not config.FILES_DIR.is_dir():
        raise FileNotFoundError(f"The folder {config.FILES_DIR} does not exist.")
    db = open_db()
    try:
        known = dict(db.execute("SELECT name, state FROM files"))
        present, first_with, changes = set(), {}, 0
        for name, path in list_files():
            present.add(name)
            try:
                data = path.read_bytes()
            except OSError:
                say(f"Busy     {name} (open in another program? Try again later.)")
                if name not in known:
                    store(db, name, "busy", [], "Could not open the file. Close it in other programs and update again.")
                continue
            state = hashlib.sha256(data).hexdigest()
            twin = first_with.setdefault(state, name)
            if twin != name:
                state = f"copy of {twin}: {state}"
            if known.get(name) == state:
                continue
            pieces = []
            if twin != name:
                note = f"Skipped. It is an exact copy of {twin}."
            else:
                try:
                    pages, note = readers.read(name, data)
                    overlap = 0 if name.lower().endswith(".csv") else None
                    for page, blocks in pages:
                        pieces += cut(blocks, name, page, overlap)
                except readers.CannotRead as e:
                    note = str(e)
            store(db, name, state, pieces, note)
            changes += 1
            say(f"{'Changed' if name in known else 'Added':8} {name} ({len(pieces)} pieces)")
        for name in known.keys() - present:
            with db:
                remove(db, name)
            changes += 1
            say(f"Removed  {name}")
        if not changes:
            say("No changes.")
    finally:
        db.close()


def status():
    """Return (files that can be searched, notes to show) as lists."""
    db = open_db()
    try:
        rows = db.execute("SELECT name, pieces, note FROM files ORDER BY name").fetchall()
    finally:
        db.close()
    return [(n, p) for n, p, _ in rows if p], [(n, note) for n, _, note in rows if note]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        update()
    except (ollama.OllamaError, FileNotFoundError) as e:
        sys.exit(str(e))
    good, notes = status()
    print(f"\nREADY: {len(good)} files")
    for name, pieces in good:
        print(f"  {name} ({pieces} pieces)")
    if notes:
        print("\nCOULD NOT READ, OR NEEDS A LOOK")
        for name, note in notes:
            print(f"  {name}: {note}")


if __name__ == "__main__":
    main()
