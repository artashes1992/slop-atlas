"""Highlight phrases that AI-written text uses far more often than human text.

Standard library only, so the file also works on its own (agent skills copy it next to the data):

    python checker.py draft.md
    python checker.py --lang ru --json < draft.txt
"""

from __future__ import annotations

import argparse
import bisect
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
CYR = re.compile(r"[а-яё]", re.I)
LANGS = ("ru", "en")
MAX_WORDS = 4


def data_dir() -> Path:
    here = Path(__file__).resolve().parent
    for cand in (here / "data", here.parent / "data", here):
        if (cand / "ru.json").exists():
            return cand
    return here / "data"


def load_atlas(lang: str) -> dict:
    return json.loads((data_dir() / f"{lang}.json").read_text(encoding="utf-8"))


def detect_lang(text: str) -> str:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "en"
    return "ru" if len(CYR.findall("".join(letters))) / len(letters) > 0.5 else "en"


def norm(word: str) -> str:
    return word.lower().replace("ё", "е")


@dataclass
class Match:
    start: int
    end: int
    text: str
    phrase: str
    ratio: float
    ai_share: float
    human_share: float
    hint: str = ""
    category: str = ""


@dataclass
class Report:
    lang: str
    words: int
    matches: list[Match] = field(default_factory=list)
    per_1000: float = 0.0
    baseline: dict = field(default_factory=dict)

    @property
    def verdict(self) -> str:
        human_p90 = self.baseline.get("human_p90")
        ai_median = self.baseline.get("ai_median")
        if human_p90 is None or ai_median is None:
            return ""
        if self.per_1000 <= self.baseline.get("human_median", 0):
            return "like a typical human page"
        if self.per_1000 <= human_p90:
            return "within the human range"
        if self.per_1000 < ai_median:
            return "above 90% of human pages"
        return "at or above a typical AI page"

    def as_dict(self) -> dict:
        return {
            "lang": self.lang,
            "words": self.words,
            "tells": len(self.matches),
            "per_1000_words": round(self.per_1000, 2),
            "verdict": self.verdict,
            "baseline": self.baseline,
            "matches": [m.__dict__ for m in self.matches],
        }


def plural_ru(n: int, one: str, few: str, many: str) -> str:
    """plural_ru(1, "слово", "слова", "слов") -> «слово»; 3 -> «слова»; 5 -> «слов»."""
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def num_ru(x: float, fmt: str = ".1f") -> str:
    return format(x, fmt).replace(".", ",")


def times_word(r: float) -> str:
    """«в 4 раза», «в 4.2 раза», «в 5 раз», «в 22 раза»."""
    if r != int(r):
        return "раза"
    n = int(r)
    return "раза" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "раз"


def check(text: str, lang: str = "auto", atlas: dict | None = None) -> Report:
    lang = detect_lang(text) if lang == "auto" else lang
    atlas = atlas or load_atlas(lang)
    index = {tuple(t["phrase"].split()): t for t in atlas["tells"]}
    tokens = [(m.start(), m.end(), norm(m.group())) for m in WORD.finditer(text)]
    matches: list[Match] = []
    i = 0
    while i < len(tokens):
        hit = None
        for n in range(min(MAX_WORDS, len(tokens) - i), 0, -1):
            key = tuple(tok[2] for tok in tokens[i : i + n])
            if key in index:
                hit = (n, index[key])
                break
        if hit:
            n, tell = hit
            start, end = tokens[i][0], tokens[i + n - 1][1]
            matches.append(Match(start, end, text[start:end], tell["phrase"], tell["ratio"], tell["ai_share"],
                                 tell["human_share"], tell.get("hint", ""), tell.get("category", "")))
            i += n
        else:
            i += 1
    words = len(tokens)
    per_1000 = len(matches) / words * 1000 if words else 0.0
    return Report(lang, words, matches, per_1000, atlas.get("baseline", {}))


RED, DIM, BOLD, RESET = "\033[31;4m", "\033[2m", "\033[1m", "\033[0m"


def render(text: str, report: Report, color: bool) -> str:
    out = []
    starts = [m.start for m in report.matches]
    lines = text.splitlines()
    pos = 0
    for line_no, line in enumerate(lines, 1):
        line_start, line_end = pos, pos + len(line)
        pos = line_end + 1
        k = bisect.bisect_left(starts, line_start)
        in_line = [m for m in report.matches[k:] if m.start < line_end]
        if not in_line:
            continue
        shown, cursor = [], line_start
        for m in in_line:
            shown.append(text[cursor : m.start])
            frag = text[m.start : min(m.end, line_end)]
            shown.append(f"{RED}{frag}{RESET}" if color else f"[{frag}]")
            cursor = min(m.end, line_end)
        shown.append(text[cursor:line_end])
        out.append(f"{DIM if color else ''}{line_no:>4}{RESET if color else ''}  {''.join(shown).strip()}")
    return "\n".join(out)


def summary(report: Report) -> str:
    if report.lang == "ru":
        n, w = len(report.matches), report.words
        head = (f"{n} {plural_ru(n, 'шаблон', 'шаблона', 'шаблонов')} ИИ "
                f"на {w} {plural_ru(w, 'слово', 'слова', 'слов')} ({num_ru(report.per_1000)} на 1000 слов)")
        base = report.baseline
        if base:
            head += (f". В корпусе: у людей медиана {num_ru(base['human_median'])}, "
                     f"90% людей ниже {num_ru(base['human_p90'])}, у ИИ медиана {num_ru(base['ai_median'])}.")
        rows = []
        seen = set()
        for m in report.matches:
            if m.phrase in seen:
                continue
            seen.add(m.phrase)
            hint = f" → {m.hint}" if m.hint else ""
            rows.append(f"  «{m.phrase}»: в {num_ru(m.ratio, 'g')} {times_word(m.ratio)} чаще у ИИ "
                        f"({m.ai_share:.0%} ИИ-страниц, {num_ru(m.human_share * 100)}% человеческих){hint}")
        return head + ("\n" + "\n".join(rows) if rows else "")
    head = f"{len(report.matches)} AI tells in {report.words} words ({report.per_1000:.1f} per 1000 words)"
    base = report.baseline
    if base:
        head += (f". Corpus: human median {base['human_median']:.1f}, 90% of human pages below "
                 f"{base['human_p90']:.1f}, AI median {base['ai_median']:.1f}.")
    rows, seen = [], set()
    for m in report.matches:
        if m.phrase in seen:
            continue
        seen.add(m.phrase)
        hint = f" -> {m.hint}" if m.hint else ""
        rows.append(f'  "{m.phrase}": {m.ratio:g}x more common in AI text ({m.ai_share:.0%} of AI pages, '
                    f"{m.human_share:.1%} of human pages){hint}")
    return head + ("\n" + "\n".join(rows) if rows else "")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="slop-atlas", description="Highlight measured AI tells in a text.")
    ap.add_argument("files", nargs="*", help="files to check; stdin if none")
    ap.add_argument("--lang", choices=("auto", *LANGS), default="auto")
    ap.add_argument("--json", action="store_true", help="print a JSON report")
    ap.add_argument("--max", type=float, default=None,
                    help="exit with code 1 when tells per 1000 words exceed this (for CI and pre-commit)")
    ap.add_argument("--no-color", action="store_true")
    args = ap.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sources = [(f, sys.stdin.read() if f == "-" else Path(f).read_text(encoding="utf-8")) for f in args.files] \
        or [("<stdin>", sys.stdin.read())]
    color = not args.no_color and sys.stdout.isatty()
    failed = False
    reports = []
    for name, text in sources:
        report = check(text, args.lang)
        reports.append({"file": name, **report.as_dict()})
        if args.max is not None and report.per_1000 > args.max:
            failed = True
        if not args.json:
            if len(sources) > 1:
                print(f"== {name}")
            body = render(text, report, color)
            if body:
                print(body + "\n")
            print(summary(report))
    if args.json:
        print(json.dumps(reports if len(reports) > 1 else reports[0], ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
