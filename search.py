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


def word_query(question):
    """Keep only letters and numbers, so symbols cannot break the search."""
    kept = "".join(c if unicodedata.category(c)[0] in "LN" or unicodedata.category(c) in ("Mn", "Mc")
                   else " " for c in question)
    words = [w for w in kept.split() if w.lower() not in COMMON]
    return " OR ".join(f'"{w}"' for w in dict.fromkeys(words))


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
