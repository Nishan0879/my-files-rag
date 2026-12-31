"""Finds the best pieces for a question, by meaning and by exact words."""
import unicodedata

import numpy as np

import config
import ingest
import ollama

# Very common words do not help the exact-word search.
COMMON = set("""a an and are as at be by did do does for from had has have how i in is it its
me my of on or that the their there these this to was were what when where which who whom whose
why will with you your को का की मा र छ हो थियो के कसको ले लाई""".split())


# Signs that join the parts of a code like AB-123, BK/2210 or 2026.12.31.
JOINERS = set("-_./:")


def kept(c):
    """Letters and numbers, and the vowel signs inside Nepali words."""
    return unicodedata.category(c)[0] in "LN" or unicodedata.category(c) in ("Mn", "Mc")


def parts(text):
    """Split text into its runs of letters and numbers."""
    return "".join(c if kept(c) else " " for c in text).split()


def is_code(chunk):
    """True for a code like AB-123: letters and numbers joined by - _ . / or :, with a number."""
    start = next((i for i, c in enumerate(chunk) if kept(c)), len(chunk))
    end = next((i for i in range(len(chunk), 0, -1) if kept(chunk[i - 1])), 0)
    inner = chunk[start:end]
    return (any(unicodedata.category(c) == "Nd" for c in inner)
            and all(kept(c) or c in JOINERS for c in inner))


def word_query(question):
    """Make the exact-word search. Keep only letters and numbers, so symbols cannot break it.

    A code like AB-123 stays one phrase, "AB 123", so its parts must sit side by side.
    Then AB-124 and XY-123 do not match.
    """
    terms = []
    for chunk in question.split():
        runs = parts(chunk)
        if len(runs) > 1 and is_code(chunk):
            terms.append(" ".join(runs))
        else:
            terms.extend(w for w in runs if w.lower() not in COMMON)
    return " OR ".join(f'"{t}"' for t in dict.fromkeys(terms))


def find(question):
    """Return [(closeness in meaning, piece)], best first."""
    db = ingest.open_db()
    try:
        rows = db.execute("SELECT id, file, page, heading, text, vector FROM pieces ORDER BY id").fetchall()
        if not rows:
            return []
        query = word_query(question)
        by_words = [r[0] for r in db.execute(
            "SELECT rowid FROM words WHERE words MATCH ? ORDER BY rank LIMIT ?",
            (query, config.CANDIDATES))] if query else []
    finally:
        db.close()

    vectors = np.frombuffer(b"".join(r[5] for r in rows), dtype=np.float32).reshape(len(rows), -1)
    closeness = vectors @ ollama.embed([question], config.QUERY_PREFIX)[0]
    place = {row[0]: i for i, row in enumerate(rows)}
    by_meaning = [rows[i][0] for i in np.argsort(-closeness)[:config.CANDIDATES]]

    # Reciprocal rank fusion: a piece that is high in both lists wins.
    points = {}
    for ranking in (by_meaning, by_words):
        for rank, piece_id in enumerate(ranking, 1):
            points[piece_id] = points.get(piece_id, 0) + 1 / (config.RRF_K + rank)
    best = sorted(points, key=points.get, reverse=True)[:config.TOP_K]
    return [(float(closeness[place[i]]), ingest.Piece(*rows[place[i]][1:5])) for i in best]
