"""Measure the help desk. Use dev while building, test only for the final numbers.

python scripts/evaluate.py search dev
python scripts/evaluate.py answers dev
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from helpdesk.config import DATA, MODELS  # noqa: E402
from helpdesk.embedder import Embedder  # noqa: E402
from helpdesk.engine import HelpDesk, made_up_numbers, numbers_in, plain_digits  # noqa: E402
from helpdesk.language import to_search_text  # noqa: E402
from helpdesk.llm import make_llm, make_prompt  # noqa: E402
from helpdesk.search import LawSearch  # noqa: E402
from helpdesk.topics import TopicModel  # noqa: E402


def load(name):
    with open(DATA / f"{name}_questions.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def has_fact(answer, facts):
    """True if the answer has at least one of the accepted facts."""
    for fact in facts.split("/"):
        fact = fact.strip()
        if fact.replace(",", "").replace(".", "").isdigit():
            if fact.replace(",", "") in numbers_in(answer):
                return True
        elif plain_digits(fact.lower()) in plain_digits(answer.lower()):
            return True
    return False


def share(part, whole):
    return round(100 * part / whole, 1) if whole else 0


def test_search(rows):
    embedder, topics = Embedder(), TopicModel()
    rows = [r for r in rows if r["sections"]]
    texts = [to_search_text(r["question"]) for r in rows]
    vectors = embedder.questions(texts)
    results = {}
    texts_used = {"law text only": (False, False), "law + notes": (True, False),
                  "law + notes + past questions": (True, True)}
    for used, (notes, questions) in texts_used.items():
        search = LawSearch(embedder, with_notes=notes, with_questions=questions)
        for how in ("keyword", "meaning", "both"):
            first, third, by_language = 0, 0, Counter()
            for r, text, vector in zip(rows, texts, vectors):
                found = [n for n, _ in search.rank(text, vector, topics.predict(vector), how)]
                right = int(r["sections"])
                first += found[0] == right
                third += right in found[:3]
                by_language[r["language"]] += found[0] == right
            name = f"{how}, {used}"
            results[name] = {"right_first": share(first, len(rows)), "in_top_3": share(third, len(rows)),
                             "right_first_by_language": {
                                 k: f"{by_language[k]}/{sum(r['language'] == k for r in rows)}"
                                 for k in ("en", "ne", "rom")}}
            print(name, results[name])
    return {"questions": len(rows), "results": results}


def test_answers(rows):
    llm = make_llm()
    blocked = []
    if llm:
        write = llm.write

        # keep LLM replies on disk so a second run is fast
        cache_file = MODELS / "llm_cache.json"
        cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}

        def spy(question, law, update=""):
            key = json.dumps(make_prompt(question, law, update), ensure_ascii=False)
            if key not in cache:
                cache[key] = write(question, law, update)
                cache_file.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            words = cache[key]
            if words and made_up_numbers(words, f"{law} {update} {question}"):
                blocked.append((question, words))
            return words
        llm.write = spy
    embedder = Embedder()
    desk = HelpDesk(embedder, TopicModel(), LawSearch(embedder), llm)
    out, count = [], Counter()
    for r in rows:
        a = desk.ask(r["question"])
        if r["sections"]:
            if a.status != "answered":
                result = "sent to HR" if a.status == "hr" else "wrongly refused"
            elif a.section != int(r["sections"]):
                result = "wrong section"
            else:
                result = "right" if has_fact(a.text, r["key_fact"]) else "right section, weak answer"
            count["can answer: " + result] += 1
        else:
            result = "wrongly answered" if a.status == "answered" else "correctly not answered"
            count["should not answer: " + result] += 1
        out.append({**r, "status": a.status, "found": a.section or "", "score": a.confidence,
                    "result": result, "written_by": a.written_by, "answer": a.text, "reason": a.reason})
    can = [o for o in out if o["sections"]]
    cannot = [o for o in out if not o["sections"]]
    answered = [o for o in out if o["status"] == "answered"]
    summary = {
        "llm": bool(llm), "questions": len(out), "can_answer": len(can), "should_not_answer": len(cannot),
        "right_answer_pct": share(sum(o["result"] == "right" for o in can), len(can)),
        "correct_refusal_pct": share(sum(o["result"] == "correctly not answered" for o in cannot), len(cannot)),
        "when_it_answers_right_pct": share(sum(o["result"] == "right" for o in answered), len(answered)),
        "llm_answers_blocked_for_made_up_numbers": len(blocked),
        "counts": dict(count),
        "right_by_language": {k: f"{sum(o['result'] == 'right' for o in can if o['language'] == k)}"
                                 f"/{sum(o['language'] == k for o in can)}" for k in ("en", "ne", "rom")}}
    print(json.dumps(summary, indent=1))
    for question, words in blocked:
        print("BLOCKED", question, "->", words)
    return summary, out


def main(what, name):
    rows = load(name)
    docs = ROOT / "docs"
    if what == "search":
        result = test_search(rows)
        (docs / f"search_{name}.json").write_text(json.dumps(result, indent=1))
        return
    summary, out = test_answers(rows)
    tag = f"{name}_{'llm' if summary['llm'] else 'no_llm'}"
    (docs / f"answers_{tag}.json").write_text(json.dumps(summary, indent=1))
    with open(docs / f"answers_{tag}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, out[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(out)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
