import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import measure  # noqa: E402


@pytest.mark.parametrize(
    ("text", "dashes", "hyphens"),
    [
        ("Москва — столица", 1, 0),
        ("Москва - столица", 1, 1),
        ("Москва – столица", 1, 0),
        ("a -- b", 1, 1),
        ("word—word", 1, 0),
        ("2020 — год", 1, 0),
        ("2020 - год", 1, 1),
        ("a — b — c", 2, 0),
        ("с 9 - 18", 0, 0),
        ("10–15 лет", 0, 0),
        ("1941 — 1945", 0, 0),
        ("кто-то", 0, 0),
    ],
)
def test_dash_counters(text, dashes, hyphens):
    count = {k: len(measure.PUNCT[k].findall(text)) for k in ("dash_any", "dash_em", "dash_en", "hyphen_as_dash")}
    assert count["dash_any"] == dashes
    assert count["hyphen_as_dash"] == hyphens
    assert count["dash_em"] + count["dash_en"] + count["hyphen_as_dash"] == dashes


@pytest.mark.parametrize(
    "text",
    [
        "**Конечно! Вот вариант текста:**\nПервый абзац.",
        "Вот текст для веб-страницы, написанный в дружелюбном тоне и рассчитанный на широкую аудиторию.\nПервый абзац.",
        "Here's a draft for the page:\nFirst paragraph.",
        "Sure! Here is the text.\nFirst paragraph.",
    ],
)
def test_chat_preamble_is_dropped(text):
    cleaned, had = measure.clean_ai(text, "Some title")
    assert had
    assert cleaned.split("\n")[0].startswith(("Первый", "First"))


@pytest.mark.parametrize("text", ["Вот уже 20 лет мы печём хлеб.", "Here is where we started in 1990."])
def test_ordinary_first_sentence_is_kept(text):
    cleaned, had = measure.clean_ai(text, "Some title")
    assert not had
    assert cleaned == text


def test_markdown_and_repeated_title_are_stripped():
    text = "# Лечение облысения\n\n## Причины\n- **Стресс** и `гормоны`\n---\n1. Первый шаг"
    cleaned, _ = measure.clean_ai(text, "Лечение облысения")
    assert cleaned == "Причины\nСтресс и гормоны\nПервый шаг"


def test_tell_shares_are_averaged_over_models(tmp_path, monkeypatch):
    """A model that wrote more pages must not outweigh the others."""
    human = [("h", "human", f"id{i}", ["plain", "words"], "plain words") for i in range(40)]
    big = [("ai", "big", f"id{i}", ["plain", "words"], "plain words") for i in range(30)]
    small = [("ai", "small", f"id{i}", ["delve", "words"], "delve words") for i in range(10)]
    rows = human + big + small

    def fake_pages(lang, split=None):
        for source, model, doc_id, toks, raw in rows:
            yield ("human" if source == "h" else source), model, doc_id, toks, raw

    monkeypatch.setattr(measure, "pages", fake_pages)
    res = measure.measure("xx", min_share=0.04, min_ratio=4.0)
    # "delve" and "delve words" are on the same pages, so pruning keeps one of the two
    tell = next(t for t in res["tells"] if t["phrase"].startswith("delve"))
    assert tell["ai_share"] == 0.5  # 100% of "small" and 0% of "big", not 10 of 40 pages
    assert tell["share_small"] == 1.0 and tell["share_big"] == 0.0
    assert tell["models"] == 1


@pytest.mark.parametrize(
    "text",
    [
        "Поскольку вы не указали контекст, я подготовил универсальный текст.\n\n---\n\nПервый абзац страницы.\n\n"
        "---\n\n### Советы по оформлению страницы:\n1. Добавьте фото.",
        "Первый абзац страницы.\n\n---\n\nЕсли пришлёте реальные данные, я встрою их в текст.",
        "Первый абзац страницы.\n\n**Примечание:** в квадратных скобках оставлены места для данных.",
        "Since you didn't specify the purpose, I have written this text for a studio.\n\nFirst paragraph.",
        "First paragraph.\n\n---\n\n*Note: I didn't have details about him, so the facts are placeholders.*",
    ],
)
def test_notes_to_the_requester_are_dropped(text):
    cleaned, had = measure.clean_ai(text, "Some title")
    assert had
    assert cleaned in ("Первый абзац страницы.", "First paragraph.")


def test_page_sections_between_rules_are_kept():
    text = ("## How it works\nFill in the form.\n\n---\n\n## What you get\nContact details for our team, who are "
            "happy to help.\n\n---\n\n## Privacy\nWe never share your information or your friend's.")
    cleaned, had = measure.clean_ai(text, "Some title")
    assert not had
    assert "happy to help" in cleaned and "Privacy" in cleaned
