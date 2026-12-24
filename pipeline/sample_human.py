"""Sample human-written web pages from before ChatGPT (FineWeb / FineWeb-2, Common Crawl dumps up to 2021).

Keeps pages whose first line looks like a title, with a body of 250-1500 words, one page per domain,
no obvious spam. Texts stay local (data/human is git-ignored); only ids, urls and titles are published.

    python pipeline/sample_human.py --lang ru --n 500
"""

from __future__ import annotations

import argparse
import json
import random
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS = "https://datasets-server.huggingface.co/rows"
SOURCES = {
    "ru": ("HuggingFaceFW/fineweb-2", "rus_Cyrl", 699_118_293),
    "en": ("HuggingFaceFW/fineweb", "sample-10BT", 14_868_862),
}
LAST_YEAR = 2021
SPAM = re.compile(
    r"казино|casino|ставк|букмекер|порн|porn|xxx|эскорт|escort|интим|секс|\bsex|viagra|виагр|займ|"
    r"кредит|\bloan|bitcoin|крипт|crypto|forex|форекс|\bcbd\b|gambl|\bslot|покер|poker|бинарн|essay writing|"
    r"dating|знакомств|lorem ipsum|cookie",
    re.I,
)
WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
CYR = re.compile(r"[а-яё]", re.I)
LAT = re.compile(r"[a-z]", re.I)


def fetch(dataset: str, config: str, offset: int, length: int = 100) -> list[dict]:
    query = {"dataset": dataset, "config": config, "split": "train", "offset": offset, "length": length}
    url = ROWS + "?" + urllib.parse.urlencode(query)
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "slop-atlas"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return [x["row"] for x in json.load(r)["rows"]]
        except Exception:
            time.sleep(3 * (attempt + 1))
    return []


def split_page(text: str, lang: str) -> tuple[str, str, int] | None:
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if len(lines) < 4:
        return None
    title = lines[0].lstrip("-–—•*# ").strip()
    n_title = len(WORD.findall(title))
    if not 2 <= n_title <= 14 or len(title) > 120 or title.endswith((".", ":", ";", ",", "!")):
        return None
    body_lines = lines[1:]
    short = sum(1 for ln in body_lines if len(WORD.findall(ln)) < 6)
    if short / len(body_lines) > 0.35:
        return None
    body = "\n".join(body_lines)
    words = WORD.findall(body)
    if not 250 <= len(words) <= 1500:
        return None
    letters = "".join(words)
    main = CYR if lang == "ru" else LAT
    if len(main.findall(letters)) / max(len(letters), 1) < 0.9:
        return None
    if SPAM.search(title) or len(SPAM.findall(body)) > 2:
        return None
    return title, body, len(words)


def dump_year(dump: str) -> int:
    m = re.search(r"CC-MAIN-(\d{4})-", dump or "")
    return int(m.group(1)) if m else 9999


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=sorted(SOURCES), required=True)
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--seed", type=int, default=24)
    ap.add_argument("--max-requests", type=int, default=400)
    args = ap.parse_args()

    dataset, config, total = SOURCES[args.lang]
    rnd = random.Random(args.seed)
    out = ROOT / "data" / "human" / f"{args.lang}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    seen_domains: set[str] = set()
    kept: list[dict] = []
    for req_no in range(args.max_requests):
        rows = fetch(dataset, config, rnd.randrange(0, total - 100))
        for row in rows:
            if dump_year(row.get("dump", "")) > LAST_YEAR or row.get("language_score", 0) < 0.9:
                continue
            domain = urllib.parse.urlparse(row.get("url", "")).netloc.lower().removeprefix("www.")
            if not domain or domain in seen_domains:
                continue
            page = split_page(row["text"], args.lang)
            if not page:
                continue
            title, body, words = page
            seen_domains.add(domain)
            kept.append({"id": row["id"], "url": row["url"], "dump": row["dump"], "title": title,
                         "words": words, "text": body})
            if len(kept) >= args.n:
                break
        print(f"request {req_no + 1}: kept {len(kept)}/{args.n}", flush=True)
        if len(kept) >= args.n:
            break
    with out.open("w", encoding="utf-8") as f:
        for doc in kept:
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    print(f"saved {len(kept)} pages to {out}")


if __name__ == "__main__":
    main()
