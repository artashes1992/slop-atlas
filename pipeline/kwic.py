"""Show a phrase in context, to decide whether it is a style tell or a topic word before curating it.

    python pipeline/kwic.py --lang ru "под ваш" "группы b" --n 4

For each phrase: how many AI and human pages use it, on how many distinct titles, and a few lines of context
from each side. Matching is on word tokens, the same way the atlas counts phrases.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import measure  # noqa: E402


def contexts(text: str, phrase: str, width: int = 70) -> list[str]:
    pattern = re.compile(r"(?<![^\W\d_])" + r"\W+".join(map(re.escape, phrase.split())) + r"(?![^\W\d_])",
                         re.IGNORECASE)
    out = []
    for m in pattern.finditer(text):
        left = text[max(0, m.start() - width):m.start()].replace("\n", " ")
        right = text[m.end():m.end() + width].replace("\n", " ")
        out.append(f"…{left}[{m.group(0)}]{right}…")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("phrases", nargs="+")
    ap.add_argument("--lang", required=True, choices=["ru", "en"])
    ap.add_argument("--n", type=int, default=3, help="contexts to show per side")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    human, _ = measure.load(args.lang)
    docs = list(measure.pages(args.lang))
    rng = random.Random(args.seed)
    for phrase in args.phrases:
        target = phrase.lower()
        hits = {"ai": [], "human": []}
        for source, model, doc_id, tokens, text in docs:
            if target in measure.ngrams(tokens):
                hits[source].append((model, human[doc_id]["title"], text))
        titles = {title for _, title, _ in hits["ai"]}
        print(f"\n=== {phrase}: AI pages {len(hits['ai'])} on {len(titles)} titles, human pages {len(hits['human'])}")
        for source in ("ai", "human"):
            sample = rng.sample(hits[source], min(args.n, len(hits[source])))
            for model, title, text in sample:
                lines = contexts(text, phrase)
                if lines:
                    print(f"  {source:5} {model[:22]:22} {title[:40]!r}: {lines[0]}")


if __name__ == "__main__":
    main()
