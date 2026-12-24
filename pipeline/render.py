"""Render everything derived from the atlas: copies for the web page and the skill, SKILL.md, README tables, charts.

    python pipeline/render.py
"""

from __future__ import annotations

import json
import re
import shutil
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("ru", "en")
PUNCT_NAMES = {
    "em_dash": "em dash —",
    "en_dash": "en dash –",
    "hyphen_as_dash": "hyphen typed as a dash ( - )",
    "dash_any": "any dash between words (— or spaced – -)",
    "colon": "colon :",
    "semicolon": "semicolon ;",
    "exclamation": "exclamation !",
    "question": "question ?",
    "ellipsis": "ellipsis …",
    "guillemets": "guillemets «»",
    "parentheses": "parentheses ()",
}
PUNCT_NAMES_RU = {
    "em_dash": "длинное тире —",
    "en_dash": "короткое тире –",
    "hyphen_as_dash": "дефис вместо тире ( - )",
    "dash_any": "любое тире между словами (— или – и - с пробелами)",
    "colon": "двоеточие :",
    "semicolon": "точка с запятой ;",
    "exclamation": "восклицательный знак !",
    "question": "вопросительный знак ?",
    "ellipsis": "многоточие …",
    "guillemets": "кавычки-ёлочки «»",
    "parentheses": "скобки ()",
}
# README.ru.md gets the same tables with Russian labels
RU = {
    "phrase": "фраза", "more often in AI text": "чаще у моделей", "AI pages": "страниц моделей",
    "human pages": "страниц людей", "instead": "чем заменить", "mark": "знак", "models": "модели",
    "people": "люди", "Russian": "русский", "English": "английский",
    "pages used to find the tells (model / human)": "страниц для поиска примет (модели / люди)",
    "held-out pages (model / human)": "отложенных страниц для проверки (модели / люди)",
    "tells in the atlas": "примет в атласе",
    "tells per 1000 words, human pages: median / 90th percentile":
        "примет на 1000 слов у людей: медиана / 90-й перцентиль",
    "tells per 1000 words, model pages: median": "примет на 1000 слов у моделей: медиана",
    "model pages above the human 90th percentile": "страниц моделей выше 90-го перцентиля людей",
    "AUC, model vs human page (held out)": "AUC: страница модели против страницы человека (отложенные)",
    "AUC on a model left out when finding the tells": "AUC на модели, которую не видели при поиске примет",
    "n/a (one model)": "нет (одна модель)",
}


def tr(text: str, ui: str) -> str:
    return RU.get(text, text) if ui == "ru" else text


MODEL_NAMES = {
    "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemini-3.5-flash": "Gemini 3.5 Flash",
    "gemini-3-flash-preview": "Gemini 3 Flash (preview)",
    "gemma-4-26b-a4b-it": "Gemma 4 26B A4B",
    "gemma-4-31b-it": "Gemma 4 31B",
    "qwen3.5:9b": "Qwen 3.5 9B",
    "claude-sonnet-5-5": "Claude Sonnet 5.5",
    "claude-opus-5-5": "Claude Opus 5.5",
    "claude-haiku-5-5": "Claude Haiku 5.5",
}


def model_name(m: str) -> str:
    return MODEL_NAMES.get(m, m)


def load_eval(lang: str) -> dict | None:
    path = ROOT / "results" / lang / "eval.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def stats_table(evals: dict[str, dict], ui: str = "en") -> str:
    """Held-out numbers for the README, straight from results/<lang>/eval.json."""
    langs = [lang for lang in LANGS if evals.get(lang)]
    names = {"ru": "Russian", "en": "English"}
    rows = ["| | " + " | ".join(tr(names[lang], ui) for lang in langs) + " |", "|---|" + "---:|" * len(langs)]

    def line(label: str, fn) -> None:
        rows.append(f"| {tr(label, ui)} | " + " | ".join(fn(evals[lang]) for lang in langs) + " |")

    line("models", lambda e: ", ".join(model_name(m) for m in e["models_in_atlas"]))
    line("pages used to find the tells (model / human)",
         lambda e: f"{e['train']['ai_pages']} / {e['train']['human_pages']}")
    line("held-out pages (model / human)",
         lambda e: f"{sum(v for k, v in e['test'].items() if k != 'human')} / {e['test'].get('human', 0)}")
    line("tells in the atlas", lambda e: str(e["tells"]))
    line("tells per 1000 words, human pages: median / 90th percentile",
         lambda e: f"{e['per_1000_words']['human']['median']:.1f} / {e['per_1000_words']['human']['p90']:.1f}")
    line("tells per 1000 words, model pages: median",
         lambda e: " · ".join(f"{model_name(m)} {e['per_1000_words'][m]['median']:.1f}"
                              for m in e["models_in_atlas"] if m in e["per_1000_words"]))
    line("model pages above the human 90th percentile",
         lambda e: f"{e['ai_pages_above_human_p90']:.0%}")
    line("AUC, model vs human page (held out)", lambda e: f"{e['auc_all_models']:.2f}")

    def unseen(e: dict) -> str:
        cross = e.get("auc_unseen_model") or {}
        if not cross:
            return tr("n/a (one model)", ui)
        return " · ".join(f"{model_name(m)} {v['auc']:.2f}" for m, v in cross.items())

    line("AUC on a model left out when finding the tells", unseen)
    return "\n".join(rows)


def load(lang: str) -> dict | None:
    path = ROOT / "slop_atlas" / "data" / f"{lang}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def pct(x: float) -> str:
    if x >= 0.1:
        return f"{x:.0%}"
    if x >= 0.01:
        return f"{x:.1%}"
    return f"{x:.2%}" if x else "0%"


def ratio_str(r: float) -> str:
    return f"{r:.0f}×" if r >= 10 else f"{r:.1f}×"


def top(atlas: dict, n: int) -> list[dict]:
    return atlas["tells"][:n]


def md_table(atlas: dict, n: int, hints: bool = True, ui: str = "en") -> str:
    cols = ["phrase", "more often in AI text", "AI pages", "human pages"] + (["instead"] if hints else [])
    head = "| " + " | ".join(tr(c, ui) for c in cols) + " |"
    sep = "|---|---:|---:|---:|" + ("---|" if hints else "")
    rows = [head, sep]
    for t in top(atlas, n):
        row = f"| {t['phrase']} | {ratio_str(t['ratio'])} | {pct(t['ai_share'])} | {pct(t['human_share'])} |"
        if hints:
            row += f" {t.get('hint', '')} |"
        rows.append(row)
    return "\n".join(rows)


def punct_table(atlases: dict[str, dict], ui: str = "en") -> str:
    langs = [lang for lang in LANGS if atlases.get(lang)]
    head = f"| {tr('mark', ui)} | " + " | ".join(
        f"{lang.upper()} {tr('models', ui)} | {lang.upper()} {tr('people', ui)}" for lang in langs) + " |"
    sep = "|---|" + "---:|---:|" * len(langs)
    rows = [head, sep]
    for key, name in PUNCT_NAMES.items():
        name = PUNCT_NAMES_RU[key] if ui == "ru" else name
        cells = []
        for lang in langs:
            p = {r["mark"]: r for r in atlases[lang]["punctuation"]}[key]
            cells += [f"{p['per_1000_words_ai']:.1f}", f"{p['per_1000_words_human']:.1f}"]
        rows.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def chart(atlas: dict, n: int = 14) -> str:
    """Dumbbell chart: share of human pages vs share of model pages for the strongest tells."""
    tells = top(atlas, n)
    width, left, right, row_h, top_pad = 760, 250, 60, 28, 64
    height = top_pad + row_h * len(tells) + 30
    max_share = max(t["ai_share"] for t in tells)
    xmax = min(1.0, (int(max_share * 10) + 1) / 10)
    span = width - left - right

    def x(v: float) -> float:
        return left + v / xmax * span

    lang_name = "Russian" if atlas["lang"] == "ru" else "English"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="Share of pages that use each phrase: people vs models ({lang_name})">',
        "<style>text{font:13px -apple-system,'Segoe UI',Helvetica,Arial,sans-serif;fill:#1f2328}"
        ".m{fill:#656d76}.g{stroke:#d8dee4}.l{stroke:#d0d7de;stroke-width:3}.h{fill:#8c959f}.a{fill:#cf222e}"
        ".t{font-weight:600;font-size:15px}"
        "@media (prefers-color-scheme:dark){text{fill:#e6edf3}.m{fill:#9198a1}.g{stroke:#30363d}"
        ".l{stroke:#3d444d}.h{fill:#9198a1}.a{fill:#ff7b72}}</style>",
        f'<text class="t" x="0" y="20">{lang_name}: share of pages that use the phrase</text>',
        '<circle class="h" cx="6" cy="40" r="5"/><text class="m" x="16" y="44">people, web pages before 2022</text>',
        '<circle class="a" cx="236" cy="40" r="5"/>'
        '<text class="m" x="246" y="44">models, pages with the same titles</text>',
    ]
    steps = 5
    for i in range(steps + 1):
        v = xmax * i / steps
        gx = x(v)
        out.append(f'<line class="g" x1="{gx:.1f}" y1="{top_pad - 8}" x2="{gx:.1f}" y2="{height - 26}"/>')
        out.append(f'<text class="m" x="{gx:.1f}" y="{height - 8}" text-anchor="middle">{v:.0%}</text>')
    for i, t in enumerate(tells):
        y = top_pad + i * row_h + row_h / 2
        xh, xa = x(t["human_share"]), x(t["ai_share"])
        out.append(f'<text x="{left - 12}" y="{y + 4:.1f}" text-anchor="end">{escape(t["phrase"])}</text>')
        out.append(f'<line class="l" x1="{xh:.1f}" y1="{y:.1f}" x2="{xa:.1f}" y2="{y:.1f}"/>')
        out.append(f'<circle class="h" cx="{xh:.1f}" cy="{y:.1f}" r="5"/>')
        out.append(f'<circle class="a" cx="{xa:.1f}" cy="{y:.1f}" r="5"/>')
        out.append(f'<text class="m" x="{xa + 10:.1f}" y="{y + 4:.1f}">{ratio_str(t["ratio"])}</text>')
    out.append("</svg>")
    return "\n".join(out)


def dash_chart(atlases: dict[str, dict]) -> str:
    """Stacked bars: dashes between words per 1000 words, split by how they were typed."""
    parts = [("dash_em", "long dash —", "e"), ("dash_en", "short dash – with spaces", "n"),
             ("hyphen_as_dash", "hyphen - with spaces", "y")]
    langs = [lang for lang in LANGS if atlases.get(lang)]
    groups = []
    for lang in langs:
        rates = {r["mark"]: r for r in atlases[lang]["punctuation"]}
        rows = [("people", {k: rates[k]["per_1000_words_human"] for k, _, _ in parts})]
        for m in atlases[lang]["corpus"]["models"]:
            rows.append((model_name(m), {k: rates[k].get(f"per_1000_{m}", 0.0) for k, _, _ in parts}))
        groups.append((lang, rows))
    width, left, right, row_h, top_pad, gap = 760, 190, 60, 26, 70, 34
    n_rows = sum(len(rows) for _, rows in groups)
    height = top_pad + n_rows * row_h + gap * len(groups) + 10
    vmax = max(sum(v.values()) for _, rows in groups for _, v in rows) or 1
    span = width - left - right

    def w(v: float) -> float:
        return v / vmax * span

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        'role="img" aria-label="Dashes between words per 1000 words, people vs models, split by how they were typed">',
        "<style>text{font:13px -apple-system,'Segoe UI',Helvetica,Arial,sans-serif;fill:#1f2328}"
        ".m{fill:#656d76}.t{font-weight:600;font-size:15px}.s{font-weight:600}"
        ".e{fill:#cf222e}.n{fill:#d4a72c}.y{fill:#8c959f}"
        "@media (prefers-color-scheme:dark){text{fill:#e6edf3}.m{fill:#9198a1}.e{fill:#ff7b72}.n{fill:#e3b341}"
        ".y{fill:#9198a1}}</style>",
        '<text class="t" x="0" y="20">Dashes between words per 1000 words, by how they were typed</text>',
    ]
    lx = 0
    for _, label, cls in parts:
        out.append(f'<rect class="{cls}" x="{lx}" y="34" width="12" height="12" rx="2"/>')
        out.append(f'<text class="m" x="{lx + 18}" y="45">{escape(label)}</text>')
        lx += 18 + 8 * len(label) + 26
    y = top_pad
    for lang, rows in groups:
        out.append(f'<text class="s" x="0" y="{y + 4}">{"Russian" if lang == "ru" else "English"}</text>')
        y += 14
        for name, vals in rows:
            out.append(f'<text x="{left - 10}" y="{y + 15}" text-anchor="end">{escape(name)}</text>')
            x0 = left
            for k, _, cls in parts:
                seg = w(vals[k])
                if seg > 0.2:
                    out.append(f'<rect class="{cls}" x="{x0:.1f}" y="{y + 3}" width="{seg:.1f}" height="17"/>')
                x0 += seg
            out.append(f'<text class="m" x="{x0 + 8:.1f}" y="{y + 16}">{sum(vals.values()):.1f}</text>')
            y += row_h
        y += gap - 14
    out.append("</svg>")
    return "\n".join(out)


def findings_block(atlases: dict[str, dict], evals: dict[str, dict], ui: str = "en") -> str:
    """The key findings for the README, every number taken from the built atlas and eval files."""
    langs = [lang for lang in LANGS if atlases.get(lang) and evals.get(lang)]
    if not langs:
        return ""
    ru = ui == "ru"

    def num(x: float, d: int = 1) -> str:
        t = f"{x:.{max(d, 2) if 0 < x < 0.1 else d}f}"
        return t.replace(".", ",") if ru else t

    def times(x: float) -> str:
        if not ru:
            return f"{x:.1f}×"
        n = round(x, 1)
        whole = n == int(n)
        last = int(n) % 10
        word = "раза" if not whole or (last in (2, 3, 4) and int(n) % 100 not in (12, 13, 14)) else "раз"
        return f"в {num(n) if not whole else int(n)} {word}"

    def mark(lang: str, key: str) -> tuple[float, float]:
        p = {r["mark"]: r for r in atlases[lang]["punctuation"]}[key]
        return p["per_1000_words_ai"], p["per_1000_words_human"]

    lang_name = {"ru": ("в русском", "in Russian"), "en": ("в английском", "in English")}
    lang_title = {"ru": ("русский", "Russian"), "en": ("английский", "English")}

    def cap(x: str) -> str:
        return x[:1].upper() + x[1:]
    out = []

    # dashes: same amount, different glyph. Dashes between words only (dash_em + dash_en + hyphen_as_dash = dash_any),
    # as in the punctuation table and the dash chart; ranges like 10–15 are not dashes between words
    def share(x: float) -> str:
        t = f"{x:.1%}" if 0.995 <= x < 1 else f"{x:.0%}"
        return t.replace(".", ",") if ru else t

    parts = []
    for lang in langs:
        em, en_, hy = mark(lang, "dash_em"), mark(lang, "dash_en"), mark(lang, "hyphen_as_dash")
        ai_all, h_all = em[0] + en_[0] + hy[0], em[1] + en_[1] + hy[1]
        parts.append((lang, ai_all, h_all, em[0] / ai_all if ai_all else 0, em[1] / h_all if h_all else 0))
    lang, ai_all, h_all, em_ai, em_h = parts[0]
    if ru:
        line = (f"**Выдаёт не тире, а его вид.** На страницах моделей {lang_name[lang][0]} {num(ai_all)} тире между словами "
                f"на 1000 слов, у людей {num(h_all)}. Но у моделей {share(em_ai)} этих тире длинные «—», а у людей "
                f"{share(em_h)}: люди ставят и короткое «–», и дефис с пробелами.")
        line += "".join(f" {cap(lang_name[lg][0])} у моделей {num(a)} тире на 1000 слов, у людей {num(h)}; длинных "
                        f"{share(ea)} и {share(eh)}." for lg, a, h, ea, eh in parts[1:])
    else:
        line = (f"**The dash is not the tell, the glyph is.** Model pages {lang_name[lang][1]} have {num(ai_all)} dashes "
                f"between words per 1000 words and human pages {num(h_all)}. But {share(em_ai)} of model dashes are em "
                f"dashes «—», against {share(em_h)} for people, who also type «–» and a hyphen between spaces.")
        line += "".join(f" {cap(lang_name[lg][1])}: {num(a)} and {num(h)} per 1000 words, {share(ea)} and "
                        f"{share(eh)} of them em dashes." for lg, a, h, ea, eh in parts[1:])
    out.append(line)

    # colons, exclamation and question marks
    co = {lang: mark(lang, "colon") for lang in langs}
    ex = {lang: mark(lang, "exclamation") for lang in langs}
    if ru:
        out.append("**Двоеточий** у моделей больше: " + "; ".join(
            f"{lang_name[lg][0]} {times(a / h)} ({num(a)} против {num(h)} на 1000 слов)" for lg, (a, h) in co.items())
            + ". **Восклицательных знаков** меньше: " + "; ".join(
            f"{lang_name[lg][0]} {num(a)} против {num(h)}" for lg, (a, h) in ex.items()) + ".")
    else:
        out.append("**Colons** are more common in model text: " + "; ".join(
            f"{times(a / h)} {lang_name[lg][1]} ({num(a)} vs {num(h)} per 1000 words)" for lg, (a, h) in co.items())
            + ". **Exclamation marks** are rarer: " + "; ".join(
            f"{num(a)} vs {num(h)} {lang_name[lg][1]}" for lg, (a, h) in ex.items()) + ".")

    # notes to the requester
    for lang in langs[:1]:
        notes = sorted(evals[lang].get("pages_with_notes_to_requester", {}).items(), key=lambda kv: -kv[1])
        if not notes:
            continue
        if ru:
            out.append(f"**Записки заказчику.** {cap(lang_name[lang][0])} модели часто оборачивали страницу в записку "
                       "тому, кто просил: вступление, пояснение или предложение что-то доработать. Доля таких ответов: "
                       + ", ".join(f"{model_name(m)} {v:.0%}" for m, v in notes) + ". Перед подсчётом записки вырезаны.")
        else:
            out.append(f"**Notes to the requester.** {cap(lang_name[lang][1])}, models often wrapped the page in a note "
                       "to the person who asked: a preamble, an explanation or an offer to change something. Share of "
                       "answers: " + ", ".join(f"{model_name(m)} {v:.0%}" for m, v in notes) + ". The notes are cut "
                       "before counting.")

    # density and separation
    for lang in langs:
        e = evals[lang]
        models = e["models_in_atlas"]
        med = {m: e["per_1000_words"][m]["median"] for m in models if m in e["per_1000_words"]}
        above = e.get("ai_pages_above_human_p90_per_model", {})
        hardest = min(above, key=above.get) if above else None
        h = e["per_1000_words"]["human"]["median"]
        cross = [v["auc"] for v in (e.get("auc_unseen_model") or {}).values()]
        if ru:
            line = (f"**Плотность, {lang_title[lang][0]}.** На типичной странице человека {num(h)} примет на 1000 слов, "
                    f"у моделей от {num(min(med.values()))} до {num(max(med.values()))}.")
            if hardest:
                line += (f" Даже у модели {model_name(hardest)}, которую поймать труднее всего, {above[hardest]:.0%} страниц "
                         "плотнее, чем 90% страниц людей.")
            line += f" AUC на отложенных заголовках {num(e['auc_all_models'], 2)}"
            if cross:
                line += (f"; для модели, которую не показывали при поиске примет, от {num(min(cross), 2)} "
                         f"до {num(max(cross), 2)}")
            out.append(line + ".")
        else:
            line = (f"**Density, {lang_title[lang][1]}.** A typical human page has {num(h)} tells per 1000 words, "
                    f"model pages {num(min(med.values()))} to {num(max(med.values()))}.")
            if hardest:
                line += (f" Even for {model_name(hardest)}, the hardest model to catch, {above[hardest]:.0%} of pages "
                         "are denser than 90% of human pages.")
            line += f" AUC on held-out titles is {num(e['auc_all_models'], 2)}"
            if cross:
                line += f"; for a model left out of the search, {num(min(cross), 2)} to {num(max(cross), 2)}"
            out.append(line + ".")
    return "\n".join(f"- {x}" for x in out)


def replace_block(text: str, name: str, body: str) -> str:
    pattern = re.compile(rf"(<!-- {re.escape(name)} -->\n).*?(<!-- /{re.escape(name)} -->)", re.S)
    if not pattern.search(text):
        raise ValueError(f"block {name!r} not found")
    return pattern.sub(lambda m: m.group(1) + body.rstrip("\n") + "\n" + m.group(2), text)


def main() -> None:
    atlases = {lang: load(lang) for lang in LANGS}
    built = [lang for lang in LANGS if atlases[lang]]
    for d in (ROOT / "docs" / "data", ROOT / "skills" / "slop-atlas" / "data", ROOT / "docs" / "img"):
        d.mkdir(parents=True, exist_ok=True)
    for lang in built:
        src = ROOT / "slop_atlas" / "data" / f"{lang}.json"
        shutil.copyfile(src, ROOT / "docs" / "data" / f"{lang}.json")
        shutil.copyfile(src, ROOT / "skills" / "slop-atlas" / "data" / f"{lang}.json")
        (ROOT / "docs" / "img" / f"chart-{lang}.svg").write_text(chart(atlases[lang]), encoding="utf-8")
    if built:
        (ROOT / "docs" / "img" / "dashes.svg").write_text(dash_chart(atlases), encoding="utf-8")
    shutil.copyfile(ROOT / "slop_atlas" / "checker.py", ROOT / "skills" / "slop-atlas" / "checker.py")

    models = sorted({m for lang in built for m in atlases[lang]["corpus"]["models"]})
    skill = (ROOT / "pipeline" / "skill_template.md").read_text(encoding="utf-8")
    skill = skill.replace("{{MODELS}}", ", ".join(model_name(m) for m in models))
    for lang in LANGS:
        body = md_table(atlases[lang], 40) if atlases[lang] else "_Not built yet._"
        skill = skill.replace(f"{{{{{lang.upper()}_TABLE}}}}", body)
    skill = skill.replace("{{PUNCT}}", punct_table(atlases))
    (ROOT / "skills" / "slop-atlas" / "SKILL.md").write_text(skill, encoding="utf-8")

    evals = {lang: load_eval(lang) for lang in built}
    for readme in (ROOT / "README.md", ROOT / "README.ru.md"):
        if not readme.exists():
            continue
        text = readme.read_text(encoding="utf-8")
        ui = "ru" if readme.name == "README.ru.md" else "en"
        for lang in built:
            text = replace_block(text, f"top:{lang}", md_table(atlases[lang], 20, hints=False, ui=ui))
        text = replace_block(text, "punct", punct_table(atlases, ui))
        text = replace_block(text, "stats", stats_table(evals, ui))
        text = replace_block(text, "findings", findings_block(atlases, evals, ui))
        readme.write_text(text, encoding="utf-8")
    print("rendered:", ", ".join(built))


if __name__ == "__main__":
    main()
