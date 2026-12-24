# Slop Atlas

Which phrases and punctuation give away AI-written text. The lists are measured on real pages rather than guessed, for Russian and English.

**[Check a text in the browser](https://artashes1992.github.io/slop-atlas/)** · [Claude Code skill](#claude-code-and-codex) · [CLI](#cli-and-python) · [How it was measured](#how-it-was-measured) · [Русская версия](README.ru.md)

Most lists of "AI words" are somebody's impressions. For this one I took web pages that people wrote before ChatGPT: FineWeb crawls from 2021 or earlier, 500 in Russian and 300 in English. Each model got the title of a page and its length and wrote its own page. Then I counted which phrases the models put on their pages many times more often than people did on theirs. Russian comes first because I could not find a measured list for it: the Russian lists I found are written by hand.

![The strongest Russian tells: share of model pages vs share of human pages](docs/img/chart-ru.svg)

<!-- findings -->
- **The dash is not the tell, the glyph is.** Model pages in Russian have 11.6 dashes between words per 1000 words and human pages 11.6. But 99.8% of model dashes are em dashes «—», against 31% for people, who also type «–» and a hyphen between spaces. In English: 2.6 and 2.2 per 1000 words, 94% and 30% of them em dashes.
- **Colons** are more common in model text: 2.1× in Russian (14.9 vs 7.1 per 1000 words); 2.1× in English (9.0 vs 4.3 per 1000 words). **Exclamation marks** are rarer: 1.4 vs 2.9 in Russian; 0.03 vs 1.2 in English.
- **Notes to the requester.** In Russian, models often wrapped the page in a note to the person who asked: a preamble, an explanation or an offer to change something. Share of answers: Gemma 4 26B A4B 88%, Gemini 3.5 Flash-Lite 37%, Claude Sonnet 5.5 29%, Qwen 3.5 9B 2%. The notes are cut before counting.
- **Density, Russian.** A typical human page has 2.8 tells per 1000 words, model pages 10.6 to 27.3. Even for Claude Sonnet 5.5, the hardest model to catch, 64% of pages are denser than 90% of human pages. AUC on held-out titles is 0.92; for a model left out of the search, 0.80 to 0.99.
- **Density, English.** A typical human page has 8.9 tells per 1000 words, model pages 24.5 to 59.7. Even for Claude Sonnet 5.5, the hardest model to catch, 70% of pages are denser than 90% of human pages. AUC on held-out titles is 0.92; for a model left out of the search, 0.83 to 0.99.
<!-- /findings -->

## The strongest tells

"More often" is how many times more common the phrase is on model pages than on human pages. The shares are the percentage of pages that use the phrase at least once; for models it is averaged over the models.

### Russian

<!-- top:ru -->
| phrase | more often in AI text | AI pages | human pages |
|---|---:|---:|---:|
| не просто | 8.9× | 42% | 4.6% |
| это не просто | 35× | 25% | 0.57% |
| заключение | 7.4× | 20% | 2.6% |
| требует | 4.2× | 24% | 5.7% |
| подход | 6.7× | 18% | 2.6% |
| понимание | 28× | 12% | 0.28% |
| делает | 4.3× | 21% | 4.8% |
| современные | 4.2× | 18% | 4.3% |
| фундамент | 63× | 8.9% | 0% |
| пожаловать | 62× | 8.6% | 0% |
| каждое | 11× | 10% | 0.85% |
| понимать | 5.7× | 14% | 2.3% |
| важно понимать | 14× | 9.5% | 0.57% |
| критически | 20× | 8.4% | 0.28% |
| особое | 6.5× | 12% | 1.7% |
| уверенность | 7.3× | 11% | 1.4% |
| начинается | 4.8× | 14% | 2.9% |
| добро | 13× | 8.9% | 0.57% |
| шаг к | 51× | 7.1% | 0% |
| разберем | 19× | 7.8% | 0.28% |
<!-- /top:ru -->

### English

![The strongest English tells](docs/img/chart-en.svg)

<!-- top:en -->
| phrase | more often in AI text | AI pages | human pages |
|---|---:|---:|---:|
| whether you | 12× | 33% | 2.4% |
| digital | 8.0× | 36% | 4.3% |
| modern | 7.6× | 34% | 4.3% |
| rather than | 6.3× | 34% | 5.3% |
| whether you are | 96× | 23% | 0% |
| landscape | 16× | 26% | 1.4% |
| specific | 4.0× | 39% | 9.6% |
| single | 4.5× | 31% | 6.7% |
| human | 5.5× | 27% | 4.8% |
| build | 5.1× | 28% | 5.3% |
| merely | 12× | 20% | 1.4% |
| than just | 68× | 16% | 0% |
| remains | 6.0× | 24% | 3.8% |
| journey | 8.1× | 21% | 2.4% |
| quiet | 9.3× | 20% | 1.9% |
| shift | 15× | 18% | 0.96% |
| moment | 5.0× | 25% | 4.8% |
| matters | 11× | 18% | 1.4% |
| essential | 5.6× | 23% | 3.8% |
| whether you are a | 61× | 14% | 0% |
<!-- /top:en -->

The full lists, with the share for every model and a rewrite hint, are in [results/ru/tells.csv](results/ru/tells.csv) and [results/en/tells.csv](results/en/tells.csv). Words that people use and models avoid are in [avoided.csv](results/ru/avoided.csv) ([English](results/en/avoided.csv)).

## Punctuation

Marks per 1000 words:

<!-- punct -->
| mark | RU models | RU people | EN models | EN people |
|---|---:|---:|---:|---:|
| em dash — | 11.6 | 3.7 | 2.5 | 0.7 |
| en dash – | 0.6 | 4.5 | 0.3 | 0.9 |
| hyphen typed as a dash ( - ) | 0.0 | 3.7 | 0.0 | 0.8 |
| any dash between words (— or spaced – -) | 11.6 | 11.6 | 2.6 | 2.2 |
| colon : | 14.9 | 7.1 | 9.0 | 4.3 |
| semicolon ; | 1.8 | 1.4 | 2.3 | 1.3 |
| exclamation ! | 1.4 | 2.9 | 0.0 | 1.2 |
| question ? | 3.7 | 2.9 | 2.4 | 2.5 |
| ellipsis … | 0.1 | 1.3 | 0.0 | 0.8 |
| guillemets «» | 9.1 | 7.4 | 0.0 | 0.0 |
| parentheses () | 5.4 | 5.0 | 2.0 | 4.2 |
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
| | Russian | English |
|---|---:|---:|
| models | Claude Sonnet 5.5, Gemini 3.5 Flash-Lite, Gemma 4 26B A4B, Qwen 3.5 9B | Claude Sonnet 5.5, Gemma 4 26B A4B, Qwen 3.5 9B |
| pages used to find the tells (model / human) | 266 / 351 | 214 / 209 |
| held-out pages (model / human) | 141 / 149 | 99 / 91 |
| tells in the atlas | 161 | 368 |
| tells per 1000 words, human pages: median / 90th percentile | 2.8 / 8.6 | 8.9 / 17.5 |
| tells per 1000 words, model pages: median | Claude Sonnet 5.5 10.6 · Gemini 3.5 Flash-Lite 18.9 · Gemma 4 26B A4B 27.3 · Qwen 3.5 9B 19.8 | Claude Sonnet 5.5 24.5 · Gemma 4 26B A4B 48.3 · Qwen 3.5 9B 59.7 |
| model pages above the human 90th percentile | 80% | 81% |
| AUC, model vs human page (held out) | 0.92 | 0.92 |
| AUC on a model left out when finding the tells | Claude Sonnet 5.5 0.80 · Gemini 3.5 Flash-Lite 0.93 · Gemma 4 26B A4B 0.99 · Qwen 3.5 9B 0.96 | Claude Sonnet 5.5 0.83 · Gemma 4 26B A4B 0.96 · Qwen 3.5 9B 0.99 |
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
