"""Build the published atlas: tells from the train split, curated, then scored on the held-out test split.

    python pipeline/build_atlas.py --lang ru

Writes slop_atlas/data/<lang>.json (used by the checker, the web page and the skill), results/<lang>/eval.json
and results/<lang>/tells.csv. Every page belongs to train or test by a hash of its human page id, so the
AI page and the human page on the same title always land in the same split.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))

import measure  # noqa: E402

from slop_atlas.checker import check  # noqa: E402

MIN_PAGES = 40  # a model with fewer pages in a language is collected but left out of the atlas


def auc(pos: list[float], neg: list[float]) -> float:
    """Probability that a random AI page scores higher than a random human page (ties count half)."""
    if not pos or not neg:
        return float("nan")
    wins = 0.0
    for p in pos:
        for n in neg:
            wins += 1.0 if p > n else 0.5 if p == n else 0.0
    return wins / (len(pos) * len(neg))


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    k = (len(values) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def curated(lang: str, tells: list[dict]) -> list[dict]:
    path = ROOT / "curation" / f"{lang}.json"
    cur = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    exclude = set(cur.get("exclude", []))
    notes = cur.get("notes", {})
    out = []
    for t in tells:
        if t["phrase"] in exclude:
            continue
        note = notes.get(t["phrase"], {})
        out.append({
            "phrase": t["phrase"],
            "ratio": t["ratio"],
            "ai_share": t["ai_share"],
            "human_share": t["human_share"],
            "category": note.get("category", ""),
            "hint": note.get("hint", ""),
            **{k: v for k, v in t.items() if k.startswith("share_")},
        })
    return out


def score_split(lang: str, atlas: dict, split: str, models: list[str], keep_text: bool = False):
    """Tells per 1000 words for every page of the split, grouped by human / model."""
    scores: dict[str, list[float]] = {}
    texts: list[tuple[str, float, int, str]] = []
    for source, model, _doc_id, toks, raw in measure.pages(lang, split):
        if len(toks) < 100 or (source == "ai" and model not in models):
            continue
        rep = check(raw, lang, atlas)
        group = "human" if source == "human" else model
        scores.setdefault(group, []).append(rep.per_1000)
        if keep_text and source == "ai":
            texts.append((group, rep.per_1000, rep.words, raw))
    return (scores, texts) if keep_text else scores


def pick_example(texts: list[tuple[str, float, int, str]], target: float) -> str:
    """A held-out model page of readable length whose density is closest to the typical model page."""
    fits = [t for t in texts if 150 <= t[2] <= 320] or texts
    return min(fits, key=lambda t: abs(t[1] - target))[3] if fits else ""


def tpr_at(pos: list[float], threshold: float) -> float:
    return sum(1 for p in pos if p > threshold) / len(pos) if pos else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True)
    ap.add_argument("--min-pages", type=int, default=MIN_PAGES)
    args = ap.parse_args()
    lang = args.lang

    _, ai_docs = measure.load(lang)
    collected = {m: len(d) for m, d in sorted(ai_docs.items())}
    models = [m for m, n in collected.items() if n >= args.min_pages]
    train = measure.measure(lang, "train", models=models)
    tells = curated(lang, train["tells"])
    atlas = {"lang": lang, "tells": tells}
    test_scores, test_texts = score_split(lang, atlas, "test", models, keep_text=True)
    human = test_scores.get("human", [])
    ai_all = [s for m in models for s in test_scores.get(m, [])]
    baseline = {
        "human_median": round(statistics.median(human), 2) if human else 0,
        "human_p90": round(pct(human, 0.9), 2),
        "ai_median": round(statistics.median(ai_all), 2) if ai_all else 0,
    }

    cross = {}
    for held_out in models:
        others = [m for m in models if m != held_out]
        if not others:
            continue
        sub = measure.measure(lang, "train", models=others)
        sub_atlas = {"lang": lang, "tells": curated(lang, sub["tells"])}
        sc = score_split(lang, sub_atlas, "test", models)
        cross[held_out] = {"trained_on": others, "tells": len(sub_atlas["tells"]),
                           "auc": round(auc(sc.get(held_out, []), sc.get("human", [])), 3)}

    evaluation = {
        "lang": lang,
        "collected_pages_per_model": collected,
        "models_in_atlas": models,
        "min_pages_per_model": args.min_pages,
        "train": {"ai_pages": train["ai_pages"], "human_pages": train["human_pages"],
                  "pages_per_model": train["pages_per_model"]},
        "test": {k: len(v) for k, v in test_scores.items()},
        "tells": len(tells),
        "auc_all_models": round(auc(ai_all, human), 3),
        "auc_per_model": {m: round(auc(test_scores.get(m, []), human), 3) for m in models},
        "auc_unseen_model": cross,
        "per_1000_words": {k: {"median": round(statistics.median(v), 2), "p90": round(pct(v, 0.9), 2)}
                           for k, v in test_scores.items() if v},
        "human_pages_with_zero_tells": round(sum(1 for s in human if s == 0) / max(len(human), 1), 3),
        "ai_pages_above_human_p90": round(tpr_at(ai_all, baseline["human_p90"]), 3),
        "ai_pages_above_human_p90_per_model": {m: round(tpr_at(test_scores.get(m, []), baseline["human_p90"]), 3)
                                               for m in models},
        "punctuation": train["punctuation"],
        "pages_with_notes_to_requester": {m: v for m, v in measure.preamble_share(lang).items() if m in models},
        "answers_left_out_as_refusals": {m: v for m, v in measure.refusal_share(lang).items() if m in models},
    }
    atlas_out = {
        "lang": lang,
        "version": 1,
        "corpus": {"human": "FineWeb-2 rus_Cyrl" if lang == "ru" else "FineWeb sample-10BT",
                   "human_years": "Common Crawl dumps up to 2021", "models": models,
                   "train_ai_pages": train["ai_pages"], "train_human_pages": train["human_pages"]},
        "baseline": baseline,
        "tells": tells,
        "punctuation": train["punctuation"],
        "avoided": train["avoided"][:40],
        "example": pick_example(test_texts, baseline["ai_median"]),
    }
    (ROOT / "slop_atlas" / "data").mkdir(parents=True, exist_ok=True)
    (ROOT / "slop_atlas" / "data" / f"{lang}.json").write_text(
        json.dumps(atlas_out, ensure_ascii=False, indent=1), encoding="utf-8")
    out = ROOT / "results" / lang
    out.mkdir(parents=True, exist_ok=True)
    (out / "eval.json").write_text(json.dumps(evaluation, ensure_ascii=False, indent=2), encoding="utf-8")
    measure.write_csv(out / "tells.csv", tells)
    measure.write_csv(out / "avoided.csv", train["avoided"])
    measure.write_csv(out / "punctuation.csv", train["punctuation"])
    with (ROOT / "data" / "human" / f"{lang}.ids.jsonl").open("w", encoding="utf-8") as f:
        for line in (ROOT / "data" / "human" / f"{lang}.jsonl").open(encoding="utf-8"):
            d = json.loads(line)
            f.write(json.dumps({k: d[k] for k in ("id", "url", "dump", "title", "words")}, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in evaluation.items() if k != "punctuation"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
