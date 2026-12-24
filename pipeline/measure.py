"""Find the phrases and punctuation that AI-written pages use far more often than human pages on the same titles.

For every word n-gram (1-4 words) it counts in how many AI pages and in how many human pages it occurs,
then ranks by a two-proportion z-score. AI shares are averaged over models, so a model with more pages
does not outweigh the others. A phrase counts as a "tell" when it is in at least 4% of AI pages and at
least 4 times more common there than in human pages (smoothed). Per-model shares show whether the tell
is shared by all models or belongs to one.

    python pipeline/measure.py --lang ru
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
PREAMBLE = re.compile(
    r"^(конечно|вот|разумеется|хорошо|отличн\w*|sure|certainly|of course|here(?:'s| is)|absolutely|okay|great)\b",
    re.I,
)
PREAMBLE_HINT = re.compile(
    r"текст|страниц|вариант|стать|контент|\btext|\bpage|\bdraft|\bversion|\barticle|\bcontent|\bcopy\b", re.I
)
PUNCT = {
    "em_dash": re.compile("—"),
    "en_dash": re.compile("–"),
    # a dash typed on a plain keyboard: " - " or " -- " between words (not a range like 9 - 18)
    "hyphen_as_dash": re.compile(r"(?<=[^\s\d]) -{1,2} (?=\S)|(?<=\S) -{1,2} (?=[^\s\d])"),
    # the two other ways to type a dash between words; with hyphen_as_dash they add up to dash_any
    "dash_em": re.compile(r"(?<!\d)(?<!\d )—|—(?! ?\d)"),
    "dash_en": re.compile(r"(?<=[^\s\d]) – (?=\S)|(?<=\S) – (?=[^\s\d])"),
    # every dash used as punctuation, however it was typed; ranges like 10–15 or 9 - 18 do not count
    "dash_any": re.compile(
        r"(?<!\d)(?<!\d )—|—(?! ?\d)|(?<=[^\s\d]) (?:–|-{1,2}) (?=\S)|(?<=\S) (?:–|-{1,2}) (?=[^\s\d])"
    ),
    "colon": re.compile(":"),
    "semicolon": re.compile(";"),
    "exclamation": re.compile("!"),
    "question": re.compile(r"\?"),
    "ellipsis": re.compile(r"…|\.\.\."),
    "guillemets": re.compile("«"),
    "parentheses": re.compile(r"\("),
}


# Notes a model writes to the person who asked, around the page itself: «Вот вариант текста…», «Если пришлёте
# данные, я встрою их в текст», "I've left placeholders in brackets", tips on layout and SEO. A block counts as
# such a note only when it both speaks to the requester (or about the model's own work) and refers to the text,
# the page, the facts or the layout.
NOTE_SPEAKS = re.compile(
    r"\bя\s+(?:\w+\s+)?(?:не\s+)?(?:подготовил|написал|сделал|оставил|указал|могу|смогу|стал|понял|наш[её]л|нахожу|"
    r"располагаю|встрою|добавлю|заполню|переделаю|адаптирую|отредактирую|выдумывал|придумывал|исходил|использовал|"
    r"постарался|старался|уч[её]л|сохранил|заменил|буду|уверен|сосредоточил|ориентировался|построил|предлагаю|"
    r"подготовлю|сделаю|напишу|перепишу|сокращу|дополню|уточню|изменю)|"
    r"\bмогу\s+(?:также\s+|ещё\s+|еще\s+|при\s+желании\s+)?(?:переделать|адаптировать|сделать|добавить|подготовить|"
    r"написать|сократить|расширить|переписать|дополнить|изменить|предложить)|"
    r"если\s+хотите,?\s+(?:я|могу)|пришлите|пришл[её]те|подставьте|вы\s+не\s+указали|вы\s+заполните|"
    r"\bI\s+(?:have|'ve|kept|left|wrote|used|assumed|treated|focused|added|made|can|could|'d|would|didn't|did\s+not|"
    r"don't|do\s+not|can't|cannot|couldn't|wasn't|haven't|aimed|tried|chose|interpreted|went)\b|\bI'(?:ve|d|ll)\b|"
    r"let\s+me\s+know|if\s+you'?d\s+like\s+(?:me|i)\b|if\s+you\s+(?:share|send|provide|give\s+me|tell\s+me)|"
    r"happy\s+to\s+(?:adjust|revise|tweak|change|expand|shorten|rewrite|tailor)|"
    r"you\s+didn't\s+specify|you\s+did\s+not\s+specify|note\s+to\s+(?:the\s+)?user",
    re.I,
)
NOTE_ABOUT = re.compile(
    r"текст|страниц|заголов|\bseo\b|плейсхолдер|placeholder|скобк|вариант|верстк|публикац|объ[её]м|\bслов\b|"
    r"данны[ехм]|сведени|факт|источник|оформлени|"
    r"\btext\b|\bpage\b|\btitle\b|headline|bracket|\bdraft\b|\bversion\b|publish|word\s+count|\bwords\b|\bcopy\b|"
    r"details|facts|information|sources?\b|layout|format",
    re.I,
)
NOTE_START = re.compile(r"^\W*(?:примечани\w*|note\s+to|notes?\s*:|editor'?s\s+note)", re.I)
# an offer that opens a paragraph: «Если нужно, могу…», "If you'd like, I can…"
OFFER_START = re.compile(
    r"^\W*(?:если\s+(?:вам\s+)?(?:нужно|хотите|интересно),?\s+(?:я\s+)?(?:могу|подготовлю|сделаю|переделаю|напишу|"
    r"дополню|сокращу)|if\s+you'?d\s+like,?\s+I|let\s+me\s+know\s+if|want\s+me\s+to)",
    re.I,
)
# «### Советы по оформлению страницы:», "**SEO tips:**", "Notes for publishing"
TIPS_HEADER = re.compile(
    r"^\W*(?:рекомендаци\w*|совет\w*|подсказк\w*|что\s+(?:можно\s+)?добавить|как\s+использовать|"
    r"tips|recommendations?|suggestions?|how\s+to\s+use|notes?\s+(?:for|on))\b"
    r"[^.!?]{0,60}(?:страниц|текст|оформлени|верстк|seo|публикац|дизайн|сайт|page|text|seo|layout|design|publish|"
    r"format|website|site)",
    re.I,
)
HR = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,}|(?:\*\s+){2,}\*)\s*$")


def is_note(block: str) -> bool:
    s = block.strip()
    return bool(
        (NOTE_SPEAKS.search(s) and NOTE_ABOUT.search(s)) or (NOTE_START.match(s) and NOTE_ABOUT.search(s))
        or OFFER_START.match(s)
    )


def strip_notes(text: str) -> tuple[str, bool]:
    """Cut the model's notes to the requester before and after the page. Returns (page, had_notes)."""
    lines = text.strip().splitlines()
    cut = False
    # 1. Parts split by horizontal rules: drop notes and tips from both ends, never the longest part.
    parts, cur = [], []
    for ln in lines:
        if HR.match(ln):
            parts.append(cur)
            cur = []
        else:
            cur.append(ln)
    parts.append(cur)
    if len(parts) > 1:
        sizes = [len(WORD.findall("\n".join(p))) for p in parts]
        main = sizes.index(max(sizes))
        lo, hi = 0, len(parts) - 1
        while lo < main and is_note("\n".join(parts[lo])):
            lo += 1
        while hi > main and (is_note("\n".join(parts[hi])) or any(TIPS_HEADER.match(ln.strip()) for ln in parts[hi])):
            hi -= 1
        cut = lo > 0 or hi < len(parts) - 1
        text = "\n\n".join("\n".join(p) for p in parts[lo:hi + 1])
    # 2. Tips section without a rule: from its heading to the end, if it sits in the second half.
    lines = text.strip().splitlines()
    total = max(1, len(WORD.findall(text)))
    seen = 0
    for i, ln in enumerate(lines):
        if seen > total / 2 and TIPS_HEADER.match(ln.strip()):
            lines = lines[:i]
            cut = True
            break
        seen += len(WORD.findall(ln))
    # 3. Note paragraphs at the head (the first three, headings skipped) and at the tail (the last three);
    # a paragraph that is plainly marked as a note («Примечание: …», "Note: …") goes wherever it is.
    blocks = [b for b in re.split(r"\n\s*\n", "\n".join(lines).strip()) if b.strip()]
    marked = [b for b in blocks if NOTE_START.match(b.strip()) and NOTE_ABOUT.search(b)]
    if marked and len(marked) < len(blocks):
        blocks = [b for b in blocks if b not in marked]
        cut = True
    i = 0
    while i < min(3, len(blocks) - 1):
        if is_note(blocks[i]):
            blocks.pop(i)
            cut = True
        elif blocks[i].lstrip().startswith("#"):
            i += 1
        else:
            break
    for _ in range(3):
        if len(blocks) > 1 and is_note(blocks[-1]):
            blocks.pop()
            cut = True
    return "\n\n".join(blocks), cut


def clean_ai(text: str, title: str) -> tuple[str, bool]:
    """Drop the chat preamble and a repeated title, strip Markdown markers, keep the words."""
    text, had_notes = strip_notes(text)
    lines = [ln.rstrip() for ln in text.strip().splitlines() if ln.strip()]
    had_preamble = had_notes
    for k, ln in enumerate(lines[:2]):
        s = ln.strip().strip("*_# ")
        if PREAMBLE.match(s) and (PREAMBLE_HINT.search(s[:160]) or s.endswith(":")):
            del lines[: k + 1]
            had_preamble = True
            break
    out = []
    norm_title = " ".join(WORD.findall(title.lower()))
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s in ("---", "***", "___"):
            continue
        s = re.sub(r"^#{1,6}\s*", "", s)
        s = re.sub(r"^\s*(?:[-*+•]|\d+[.)])\s+", "", s)
        s = s.replace("*", "").replace("__", "").replace("`", "")
        if i < 3 and " ".join(WORD.findall(s.lower())) == norm_title:
            continue
        out.append(s)
    return "\n".join(x for x in out if x), had_preamble


def words(text: str) -> list[str]:
    return [w.lower().replace("ё", "е") for w in WORD.findall(text)]


def ngrams(tokens: list[str], n_max: int = 4) -> set[str]:
    grams = set()
    for n in range(1, n_max + 1):
        for i in range(len(tokens) - n + 1):
            grams.add(" ".join(tokens[i : i + n]))
    return grams


def zscore(a: int, na: int, h: int, nh: int) -> float:
    p = (a + h) / (na + nh)
    if p in (0, 1):
        return 0.0
    se = math.sqrt(p * (1 - p) * (1 / na + 1 / nh))
    return (a / na - h / nh) / se


def ratio(a: int, na: int, h: int, nh: int) -> float:
    return ((a + 0.5) / (na + 1)) / ((h + 0.5) / (nh + 1))


def split_of(doc_id: str) -> str:
    return "test" if int(hashlib.sha1(doc_id.encode()).hexdigest(), 16) % 10 < 3 else "train"


def load(lang: str) -> tuple[dict[str, dict], dict[str, dict[str, dict]]]:
    human = {}
    for line in (ROOT / "data" / "human" / f"{lang}.jsonl").open(encoding="utf-8"):
        d = json.loads(line)
        human[d["id"]] = d
    ai: dict[str, dict[str, dict]] = {}
    for path in sorted((ROOT / "data" / "ai").glob(f"{lang}.*.jsonl")):
        for line in path.open(encoding="utf-8"):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d["id"] in human and d.get("text", "").strip():
                ai.setdefault(d["model"], {})[d["id"]] = d
    return human, ai


def pages(lang: str, split: str | None = None):
    """Yield (source, model, id, tokens, raw_text) for human and AI pages, optionally one split only."""
    human, ai = load(lang)
    for doc_id, d in human.items():
        if split and split_of(doc_id) != split:
            continue
        yield "human", "human", doc_id, words(d["text"]), d["text"]
    for model, docs in ai.items():
        for doc_id, d in docs.items():
            if split and split_of(doc_id) != split:
                continue
            text, _ = clean_ai(d["text"], human[doc_id]["title"])
            tokens = words(text)
            if is_refusal(tokens, d.get("prompt", "")):
                continue
            yield "ai", model, doc_id, tokens, text


def is_refusal(tokens: list[str], prompt: str) -> bool:
    """A model answer with less than 40% of the asked length after cleaning is a refusal or a question back
    («Напишите, какой вариант вам подходит»), not a page; it is left out of the counts."""
    m = re.search(r"(\d+)\s*(?:слов|words)", prompt)
    return bool(m) and len(tokens) < 0.4 * int(m.group(1))


def refusal_share(lang: str) -> dict[str, float]:
    """Share of model answers left out as refusals or questions back (see is_refusal)."""
    human, ai = load(lang)
    out = {}
    for model, docs in sorted(ai.items()):
        flags = [is_refusal(words(clean_ai(d["text"], human[i]["title"])[0]), d.get("prompt", ""))
                 for i, d in docs.items()]
        out[model] = round(sum(flags) / len(flags), 3) if flags else 0.0
    return out


def preamble_share(lang: str) -> dict[str, float]:
    """Share of model pages wrapped in a note to the requester: a chat preamble such as «Вот текст для
    веб-страницы…», or a note before or after the page («Если пришлёте данные, я встрою их в текст»)."""
    human, ai = load(lang)
    out = {}
    for model, docs in sorted(ai.items()):
        flags = [clean_ai(d["text"], human[i]["title"])[1] for i, d in docs.items()]
        out[model] = round(sum(flags) / len(flags), 3) if flags else 0.0
    return out


# Function words. A phrase made only of them ("or a", "it is the", «ли вы») gives no advice and is not listed.
# "just", "whether", «просто» are left out on purpose: "not just", "whether you are", «не просто» are real tells.
STOP = {
    "en": set("""a an the and or but if then than so as at by for from in into of on onto to with without about over
        under between through after before during up down out off is are was were be been being am do does did have has
        had will would can could should may might must shall it its this that these those there here where when what
        which who whom whose why how i me my we us our you your he him his she her they them their not no nor all any
        both each some such more most very too also only own same other s t don isn aren doesn re ve ll d m""".split()),
    "ru": set("""и в во не что он на я с со как а то все всё она так его но да ты к у же вы за бы по ее её мне было от
        меня еще ещё нет о об из ему когда ли если или ни быть был до вас вам там себя ей они тут где есть для мы их
        чем была без под будет кто этот того этого это эта эти этой эту этом тот та те при после над через нас наш
        наша наше наши нашей нашего нам про них ваш ваша ваше ваши вашего вашей вашим вашу им ним ней него который
        которая которое которые чтобы также тоже уже вот ж""".split()),
}


def only_function_words(phrase: str, lang: str) -> bool:
    return all(w in STOP.get(lang, ()) for w in phrase.split())


def measure(lang: str, split: str | None = None, models: list[str] | None = None,
            min_share: float = 0.04, min_ratio: float = 4.0, min_z: float = 3.0) -> dict:
    """Phrases that model pages use far more often than human pages.

    Model pages are written for titles drawn from the human sample, so both sides cover the same mix of
    topics. A phrase is kept when it is on at least min_share of a model's pages (averaged over models),
    min_ratio times more often than on human pages, and the difference passes a two-proportion z-test
    at min_z (3.0 is about p < 0.0013, one-sided).
    """
    df_h: Counter = Counter()
    df_ai: Counter = Counter()
    df_model: dict[str, Counter] = {}
    n_h = n_ai = 0
    ai_titles: set[str] = set()
    n_model: Counter = Counter()
    words_h = words_ai = 0
    punct_h: Counter = Counter()
    punct_model: dict[str, Counter] = {}
    words_model: Counter = Counter()
    for source, model, _doc_id, toks, raw in pages(lang, split):
        if source == "ai" and models and model not in models:
            continue
        grams = ngrams(toks)
        marks = Counter({k: len(rx.findall(raw)) for k, rx in PUNCT.items()})
        if source == "human":
            n_h += 1
            words_h += len(toks)
            df_h.update(grams)
            punct_h.update(marks)
        else:
            n_ai += 1
            ai_titles.add(_doc_id)
            words_ai += len(toks)
            n_model[model] += 1
            words_model[model] += len(toks)
            df_ai.update(grams)
            df_model.setdefault(model, Counter()).update(grams)
            punct_model.setdefault(model, Counter()).update(marks)

    names = sorted(df_model)

    def macro(gram: str) -> dict[str, float]:
        return {m: df_model[m].get(gram, 0) / n_model[m] for m in names}

    min_n = min(n_model.values()) if n_model else 1
    rows = []
    for gram, a in df_ai.items():
        if a < min_share * min_n:  # cannot reach min_share on average over models
            continue
        shares = macro(gram)
        share = sum(shares.values()) / len(shares)
        if share < min_share or only_function_words(gram, lang):
            continue
        h = df_h.get(gram, 0)
        a_eq = share * n_ai  # pages it would have if every model had written the same number of pages
        r = ratio(a_eq, n_ai, h, n_h)
        z = zscore(a_eq, n_ai, h, n_h)
        if r < min_ratio or z < min_z:
            continue
        rows.append({
            "phrase": gram,
            "words": gram.count(" ") + 1,
            "ai_pages": a,
            "ai_share": round(share, 4),
            "human_pages": h,
            "human_share": round(h / n_h, 4),
            "ratio": round(r, 1),
            "z": round(z, 2),
            "models": sum(1 for v in shares.values() if v >= min_share / 2),
            **{f"share_{m}": round(v, 4) for m, v in shares.items()},
        })
    rows = spread_over_titles(rows, lang, split, models, len(ai_titles))
    rows.sort(key=lambda x: -x["z"])
    rows = prune(rows)

    avoided = []
    for gram, h in df_h.items():
        if h / n_h < 0.06 or gram.count(" ") > 1 or only_function_words(gram, lang):
            continue
        shares = macro(gram)
        share = sum(shares.values()) / max(len(shares), 1)
        a_eq = share * n_ai
        r = ratio(h, n_h, a_eq, n_ai)
        z = zscore(h, n_h, a_eq, n_ai)
        if r >= 4 and z >= min_z:
            avoided.append({"phrase": gram, "human_share": round(h / n_h, 4), "ai_share": round(share, 4),
                            "ratio": round(r, 1), "z": round(z, 2)})
    avoided.sort(key=lambda x: -x["z"])

    punct = []
    for k in PUNCT:
        per_h = punct_h[k] / max(words_h, 1) * 1000
        per_m = {m: punct_model[m][k] / max(words_model[m], 1) * 1000 for m in names}
        per_ai = sum(per_m.values()) / max(len(per_m), 1)
        punct.append({"mark": k, "per_1000_words_ai": round(per_ai, 2), "per_1000_words_human": round(per_h, 2),
                      "ratio": round((per_ai + 0.01) / (per_h + 0.01), 2),
                      **{f"per_1000_{m}": round(v, 2) for m, v in per_m.items()}})
    return {"lang": lang, "split": split or "all", "ai_pages": n_ai, "human_pages": n_h,
            "pages_per_model": dict(n_model), "words_ai": words_ai, "words_human": words_h,
            "tells": rows, "avoided": avoided[:80], "punctuation": punct}


def spread_over_titles(rows: list[dict], lang: str, split: str | None, models: list[str] | None,
                       n_titles: int) -> list[dict]:
    """Keep a phrase only if model pages on many different titles use it.

    Several models writing about the same title share its topic words (a page on mould says "damp"
    in every model), which says nothing about AI style. A tell has to show up on at least 5 titles
    and at least 3% of them.
    """
    if not rows:
        return rows
    cand = {r["phrase"] for r in rows}
    seen: dict[str, set[str]] = {g: set() for g in cand}
    for source, model, doc_id, toks, _raw in pages(lang, split):
        if source != "ai" or (models and model not in models):
            continue
        for g in ngrams(toks) & cand:
            seen[g].add(doc_id)
    need = max(5, math.ceil(0.03 * n_titles))
    out = []
    for r in rows:
        if len(seen[r["phrase"]]) >= need:
            r["titles"] = len(seen[r["phrase"]])
            out.append(r)
    return out


def prune(rows: list[dict]) -> list[dict]:
    """Drop a phrase when a kept phrase contains it (or it contains a kept one) with almost the same pages."""
    kept: list[dict] = []
    by_word: dict[str, list[int]] = {}
    for row in rows:
        p = f" {row['phrase']} "
        candidates = {k for w in row["phrase"].split() for k in by_word.get(w, ())}
        redundant = False
        for k in candidates:
            q = f" {kept[k]['phrase']} "
            close = abs(row["ai_pages"] - kept[k]["ai_pages"]) <= 0.25 * max(row["ai_pages"], kept[k]["ai_pages"])
            if (p in q or q in p) and close:
                redundant = True
                break
        if not redundant:
            kept.append(row)
            for w in set(row["phrase"].split()):
                by_word.setdefault(w, []).append(len(kept) - 1)
    return kept


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", required=True)
    ap.add_argument("--split", choices=["train", "test"], default=None)
    args = ap.parse_args()
    res = measure(args.lang, args.split)
    out = ROOT / "results" / args.lang
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "tells.csv", res["tells"])
    write_csv(out / "avoided.csv", res["avoided"])
    write_csv(out / "punctuation.csv", res["punctuation"])
    summary = {k: v for k, v in res.items() if k not in ("tells", "avoided", "punctuation")}
    summary["tells_found"] = len(res["tells"])
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for row in res["tells"][:60]:
        shares = " ".join(f"{k[6:]}={v:.0%}" for k, v in row.items() if k.startswith("share_"))
        print(f"{row['z']:6.1f} x{row['ratio']:<6} ai {row['ai_share']:.0%} human {row['human_share']:.1%} | "
              f"{row['phrase']} | {shares}")


if __name__ == "__main__":
    main()
