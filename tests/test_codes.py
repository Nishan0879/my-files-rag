"""Checks that a code like AB-123 matches only AB-123 in the exact-word search.

Look-alike codes (AB-124, XY-123, 123-AB) are the distractors. This test needs
no Ollama and no files. It takes about one second.

Use: python tests/test_codes.py
"""
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import search

# The same rows as a price list, one row in each piece.
PIECES = {
    1: "Item: Reading lamp; Code: AB-123; Price in dollars: 36",
    2: "Item: Desk lamp; Code: AB-124; Price in dollars: 41",       # same letters
    3: "Item: Floor lamp; Code: XY-123; Price in dollars: 58",      # same number
    4: "Item: Wall lamp; Code: 123-AB; Price in dollars: 19",       # same parts, other order
    5: "Shelf AB is in aisle 123. Lamps are on the left.",          # same parts, far apart
    6: "Item: Notebook; Code: BK-3307; Price in dollars: 5",
}

# (question, the only pieces its exact-word search may find)
CASES = [
    ("AB-123", {1}),
    ("ab-123", {1}),                       # small letters
    ("(AB-123)?", {1}),                    # symbols around the code
    ("AB-124", {2}),
    ("XY-123", {3}),
    ("123-AB", {4}),
    ("AB/123", {1}),                       # another sign between the parts
    ("AB-125", set()),                     # a code that is not in the files
]

# (question, the piece that must come first)
FIRST = [
    ("What is the price of AB-123?", 1),
    ("How much does XY-123 cost?", 3),
    ("What is the price of BK-3307?", 6),
]


def main():
    db = sqlite3.connect(":memory:")
    # The same table as in ingest.py.
    db.execute("""CREATE VIRTUAL TABLE words USING fts5(
                  text, tokenize = "unicode61 categories 'L* N* Co Mn Mc'")""")
    db.executemany("INSERT INTO words (rowid, text) VALUES (?, ?)", PIECES.items())

    def match(question):
        query = search.word_query(question)
        return [r[0] for r in db.execute(
            "SELECT rowid FROM words WHERE words MATCH ? ORDER BY rank", (query,))]

    failed = 0
    for question, allowed in CASES:
        found = set(match(question))
        ok = found == allowed
        failed += not ok
        print(f"{'OK    ' if ok else 'FAILED'} {question:32} found {sorted(found)}, wanted {sorted(allowed)}")
    for question, piece in FIRST:
        found = match(question)
        ok = bool(found) and found[0] == piece
        failed += not ok
        print(f"{'OK    ' if ok else 'FAILED'} {question:32} first {found[:1]}, wanted [{piece}]")

    print(f"\n{len(CASES) + len(FIRST) - failed} of {len(CASES) + len(FIRST)} correct")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
