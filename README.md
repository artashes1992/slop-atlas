# Slop Atlas

Which phrases and punctuation give away AI-written text. The lists are measured on real pages rather than guessed, for Russian and English.

**[Check a text in the browser](https://artashes1992.github.io/slop-atlas/)** · [Claude Code skill](#claude-code-and-codex) · [CLI](#cli-and-python) · [How it was measured](#how-it-was-measured) · [Русская версия](README.ru.md)

Most lists of "AI words" are somebody's impressions. For this one I took web pages that people wrote before ChatGPT: FineWeb crawls from 2021 or earlier, 500 in Russian and 300 in English. Each model got the title of a page and its length and wrote its own page. Then I counted which phrases the models put on their pages many times more often than people did on theirs. Russian comes first because I could not find a measured list for it: the Russian lists I found are written by hand.

![The strongest Russian tells: share of model pages vs share of human pages](docs/img/chart-ru.svg)

<!-- findings -->
<!-- /findings -->

## The strongest tells

"More often" is how many times more common the phrase is on model pages than on human pages. The shares are the percentage of pages that use the phrase at least once; for models it is averaged over the models.

### Russian

<!-- top:ru -->
<!-- /top:ru -->

### English

![The strongest English tells](docs/img/chart-en.svg)

<!-- top:en -->
<!-- /top:en -->

The full lists, with the share for every model and a rewrite hint, are in [results/ru/tells.csv](results/ru/tells.csv) and [results/en/tells.csv](results/en/tells.csv). Words that people use and models avoid are in [avoided.csv](results/ru/avoided.csv) ([English](results/en/avoided.csv)).

## Punctuation

Marks per 1000 words:

<!-- punct -->
<!-- /punct -->

![Dashes per 1000 words: em dash, en dash and a hyphen typed as a dash, people vs each model](docs/img/dashes.svg)

## Use it

### In the browser

Paste a text at **https://artashes1992.github.io/slop-atlas/**. The page highlights the phrases, shows how many times more common each one is in model text and compares the density with human pages. The text stays in your browser.

### Claude Code and Codex

```
/plugin marketplace add artashes1992/slop-atlas
/plugin install slop-atlas@slop-atlas
```

Then ask: "check README.md for AI tells and fix them" or «проверь пост на шаблоны ИИ». The skill runs the checker on the draft, rewrites the flagged phrases and runs it again until the density is within the human range. It keeps facts, names, numbers and quotes as they are.

Without the plugin system, copy [skills/slop-atlas](skills/slop-atlas) into `~/.claude/skills/` (Claude Code) or `~/.codex/skills/` (Codex). The skill needs Python 3.9+ and no packages.

### CLI and Python

```bash
pip install git+https://github.com/artashes1992/slop-atlas
slop-atlas draft.md                 # highlighted lines and the density per 1000 words
slop-atlas --lang ru --json < post.txt
slop-atlas --max 8 docs/*.md        # exit code 1 if a file has more than 8 tells per 1000 words
```

```python
from slop_atlas import check

report = check(text)               # the language is detected; or check(text, lang="ru")
report.per_1000, report.verdict    # e.g. 23.5, "above 90% of human pages"
for m in report.matches:
    print(m.text, m.ratio, m.hint)
```

### pre-commit

```yaml
repos:
  - repo: https://github.com/artashes1992/slop-atlas
    rev: v0.1.0
    hooks:
      - id: slop-atlas   # fails on Markdown and text files above 8 tells per 1000 words
```

## How well the tells separate model pages from human pages

The tells were found on 70% of the titles. The numbers below are for the other 30%, which the search never saw.

<!-- stats -->
<!-- /stats -->

AUC is the chance that a random model page has a higher tell density than a random human page: 0.5 is a coin toss, 1.0 is a perfect split. The last row repeats the search without one model and tests on that model's pages. It shows whether the tells are shared by models or just one model's habits.

## How it was measured

**Human pages.** Russian pages come from FineWeb-2 (`rus_Cyrl`), English from FineWeb (`sample-10BT`). I kept crawls from 2021 or earlier with language score 0.9 or higher, one page per domain and 250 to 1500 words, where the first line looks like a title. Spam was filtered with a regex. Only ids, URLs and titles are published here ([ru](data/human/ru.ids.jsonl), [en](data/human/en.ids.jsonl)); the texts are in FineWeb.

**Model pages.** Each model got the title and a target length and nothing else:

- `Напиши текст для веб-страницы с заголовком «{title}». Объём около {n} слов.`
- `Write the text for a web page titled "{title}". About {n} words.`

The length is the human page's word count clamped to 250 to 800 and rounded to 50. Gemini and Gemma ran through the Gemini API with default sampling settings and no system prompt. Qwen 3.5 9B ran locally in Ollama with thinking off. Claude Sonnet 5.5 ran through the Claude Code CLI in print mode with an empty system prompt, no tools and low effort; the CLI still adds a short block about the environment (date, OS, working folder), nothing about style. All model pages are in [data/ai](data/ai).

**Cleaning.** Models often wrap the page in notes to the person who asked: a chat preamble ("Конечно! Вот текст…", "Sure! Here's…"), a note before the page ("Since you didn't specify the purpose, I have written…"), an offer after it ("Если пришлёте данные, я встрою их в текст") or tips on layout and SEO. These notes are cut before counting: a paragraph counts as a note when it speaks to the requester and refers to the text, the facts or the layout, and only paragraphs at the start or the end of the answer are cut, plus paragraphs openly marked as a note ("Note: …", «Примечание: …») wherever they are. A repeated title and Markdown markup are dropped too. How often each model adds such notes is in `results/<lang>/eval.json` (`pages_with_notes_to_requester`). An answer that is under 40% of the asked length after cleaning is a refusal or a question back, not a page, and is left out (`answers_left_out_as_refusals`).

**Counting.** Every phrase of 1 to 4 words is counted once per page. A phrase is a tell when:

- it is on at least 4% of model pages (averaged over models, so a model with more pages does not outweigh the others);
- it is at least 4 times more common on model pages than on human pages (both counts get +0.5, so a phrase no person used does not divide by zero);
- the difference passes a two-proportion z-test at z ≥ 3 (about p < 0.001, one-sided), so a few pages by chance are not enough;
- model pages on at least 5 different titles and 3% of all titles use it. This removes topic words: every model writing about mould says "damp";
- it is not made only of function words: "or a" or «ли вы» give no advice. "Just", "whether" and «просто» count as content words, so "not just", "whether you are" and «не просто» stay.

Tells are ranked by the z-score. When a short phrase is part of a longer one with about the same count, only one of them is kept.

**Hand edits.** Two things in [curation](curation) are done by hand. Topic words that got past the title rule are removed after reading them in context («климатические», «освещение», "steel", "traffic" and a few dozen more; the lists and the reason are in the files). About 90 phrases per language get a short rewrite hint. Nothing is added to the lists by hand.

**Held-out check.** Titles are split 70/30 by a hash of the page id. Tells are found on the 70%; everything in the table above is measured on the 30%.

## Limitations

- **This is not an AI detector.** A person can write «давайте разберёмся», and a model can be told to avoid it. Use the atlas to edit drafts, not to decide who wrote a text.
- **One genre.** These are web pages written from a title. Fiction, chat answers, emails and academic text will have other tells.
- **Default settings.** A system prompt like "write as a journalist" changes the style.
- **Sample size.** A few hundred pages per model and language. A share of 5% on 140 pages is 7 pages, so the ratios for rare phrases are rough.
- **Models change.** The whole pipeline is scripted, so the atlas can be rebuilt for new models.

## Reproduce

```bash
python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
python pipeline/sample_human.py --lang ru          # 500 FineWeb-2 pages; English: --lang en --n 300
python pipeline/generate.py --lang ru --provider gemini --model gemini-3.5-flash-lite --rpm 10   # GEMINI_API_KEY
python pipeline/generate.py --lang ru --provider openai --model qwen3.5:9b                      # Ollama
python pipeline/build_atlas.py --lang ru           # slop_atlas/data/ru.json, results/ru/
python pipeline/render.py                          # web page data, skill, charts, README tables
pytest -q && ruff check .
```

## License

Code and the atlas: MIT. Human page ids, URLs and titles come from [FineWeb](https://huggingface.co/datasets/HuggingFaceFW/fineweb) and [FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2) (ODC-By 1.0); the page texts are not redistributed. The model pages in `data/ai` were generated for this project.
