import json

import pytest

from slop_atlas import checker
from slop_atlas.checker import check, detect_lang, main


def tell(phrase, ratio=10.0, ai=0.3, human=0.01, hint=""):
    return {"phrase": phrase, "ratio": ratio, "ai_share": ai, "human_share": human, "hint": hint, "category": ""}


ATLAS_RU = {
    "lang": "ru",
    "baseline": {"human_median": 1.0, "human_p90": 3.0, "ai_median": 9.0},
    "tells": [tell("именно поэтому"), tell("идеальный выбор", hint="подходит, если…"), tell("является"),
              tell("является ключевым", ratio=40)],
}
ATLAS_EN = {"lang": "en", "baseline": {}, "tells": [tell("delve into"), tell("tapestry"), tell("well-being")]}


def test_detect_lang():
    assert detect_lang("Именно поэтому мы здесь.") == "ru"
    assert detect_lang("Let us delve into it.") == "en"
    assert detect_lang("1234 !!!") == "en"


def test_longest_phrase_wins_and_case_and_yo():
    text = "Это ЯВЛЯЕТСЯ КЛЮЧЕВЫМ фактором. Он является частью. Именно поэтому ёлка — идеальный выбор."
    rep = check(text, "ru", ATLAS_RU)
    assert [m.phrase for m in rep.matches] == ["является ключевым", "является", "именно поэтому", "идеальный выбор"]
    first = rep.matches[0]
    assert text[first.start : first.end] == "ЯВЛЯЕТСЯ КЛЮЧЕВЫМ"
    assert rep.matches[-1].hint == "подходит, если…"


def test_yo_is_normalized_in_text():
    atlas = {"lang": "ru", "baseline": {}, "tells": [tell("еще более")]}
    assert len(check("Ещё более важно.", "ru", atlas).matches) == 1


def test_words_inside_other_words_do_not_match():
    rep = check("A tapestried wall and well-being-ish talk; well being.", "en", ATLAS_EN)
    assert [m.phrase for m in rep.matches] == []
    rep = check("Our well-being matters.", "en", ATLAS_EN)
    assert [m.text for m in rep.matches] == ["well-being"]


def test_density_and_verdict():
    words = ["слово"] * 196 + ["именно", "поэтому", "является", "ключевым"]
    rep = check(" ".join(words), "ru", ATLAS_RU)
    assert rep.words == 200
    assert len(rep.matches) == 2
    assert rep.per_1000 == pytest.approx(10.0)
    assert rep.verdict == "at or above a typical AI page"
    assert check("слово " * 200, "ru", ATLAS_RU).verdict == "like a typical human page"
    assert check("", "ru", ATLAS_RU).per_1000 == 0.0


def test_cli_json_and_threshold(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(checker, "load_atlas", lambda lang: ATLAS_RU if lang == "ru" else ATLAS_EN)
    draft = tmp_path / "draft.md"
    draft.write_text("Именно поэтому это идеальный выбор. " + "слово " * 40, encoding="utf-8")
    assert main([str(draft), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["lang"] == "ru" and out["tells"] == 2 and out["matches"][0]["phrase"] == "именно поэтому"
    assert main([str(draft), "--max", "5", "--no-color"]) == 1
    text = capsys.readouterr().out
    assert "[Именно поэтому]" in text and "шаблон" in text
    assert main([str(draft), "--max", "100"]) == 0


def test_shipped_atlases_load_and_have_tells():
    for lang in ("ru", "en"):
        try:
            atlas = checker.load_atlas(lang)
        except FileNotFoundError:
            pytest.skip("atlas data not built yet")
        assert atlas["lang"] == lang
        assert len(atlas["tells"]) >= 20
        phrases = [t["phrase"] for t in atlas["tells"]]
        assert len(phrases) == len(set(phrases))
        for t in atlas["tells"]:
            assert t["phrase"] == t["phrase"].lower().strip()
            assert t["ratio"] >= 4 and 0 < t["ai_share"] <= 1
