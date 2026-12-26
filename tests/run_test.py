"""Checks the search and the answers with the questions in questions.csv.

Use: python tests/run_test.py            full test, a few minutes
     python tests/run_test.py --search   search only, fast

In questions.csv, "|" means "or", and ";" means "and".
"""
import csv
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import answer
import config
import search


def has(text, rule):
    text = text.lower()
    return all(any(word.lower() in text for word in part.split("|")) for part in rule.split(";"))


def main():
    search_only = "--search" in sys.argv
    with open(Path(__file__).with_name("questions.csv"), encoding="utf-8-sig", newline="") as f:
        questions = list(csv.DictReader(f))
    results = []
    for q in questions:
        start = time.time()
        found = search.find(q["question"])
        real = q["type"] != "no_answer"
        rank = next((n for n, (_, p) in enumerate(found, 1) if real and p.file == q["file"]
                     and any(t in p.text for t in q["text_in_piece"].split("|"))), 0)
        closest = max((score for score, _ in found), default=0)
        text, right, source_right, used = "", "", "", []
        if not search_only:
            if answer.too_weak(found):
                text = config.DONT_KNOW
            else:
                *_, (text, used, _) = answer.write(q["question"], found)
            right = has(text, q["answer_must_have"]) if real else text == config.DONT_KNOW
            if real:                       # is the fact really in a source that it points to?
                source_right = any(p.file == q["file"] and any(t in p.text for t in q["text_in_piece"].split("|"))
                                   for _, p in (found[n - 1] for n in used))
        results.append({"id": q["id"], "type": q["type"], "found_at": rank if real else "",
                        "closest": round(closest, 3), "answer_right": right, "source_right": source_right,
                        "seconds": round(time.time() - start), "question": q["question"], "answer": text})
        r = results[-1]
        found_text = (f"search {'OK #' + str(rank) if rank else 'MISSED'}" if real else "no answer here")
        print(f"{r['id']:>2} {found_text:15} closest {closest:.2f}  "
              f"{'' if search_only else 'answer ' + ('OK   ' if right else 'WRONG') + (' source WRONG' if source_right is False else '')}  {q['question']}", flush=True)
        if text:
            print(f"     {text}", flush=True)

    real = [r for r in results if r["type"] != "no_answer"]
    none = [r for r in results if r["type"] == "no_answer"]
    print(f"\nSEARCH   {sum(bool(r['found_at']) for r in real)} of {len(real)} correct")
    print(f"CLOSEST  with an answer: lowest {min(r['closest'] for r in real):.2f}. "
          f"With no answer: highest {max(r['closest'] for r in none):.2f}")
    if not search_only:
        print(f"ANSWERS  {sum(r['answer_right'] for r in real)} of {len(real)} correct")
        print(f"SOURCES  {sum(r['source_right'] for r in real)} of {len(real)} point to the correct piece")
        print(f"NO ANSWER  {sum(r['answer_right'] for r in none)} of {len(none)} said \"I don't know\" (goal: all)")
        out = config.ROOT / "data" / "test_results.csv"
        with open(out, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, results[0].keys())
            writer.writeheader()
            writer.writerows(results)
        print(f"Saved in {out}")


if __name__ == "__main__":
    main()
