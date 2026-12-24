"""Ask a model to write a page for every human title, with the same target length.

    python pipeline/generate.py --lang ru --provider gemini --model gemini-3.5-flash-lite --rpm 12
    python pipeline/generate.py --lang ru --provider openai --model qwen3.5:9b --limit 250

Providers: gemini (Google AI Studio key in GEMINI_API_KEY) and openai (any OpenAI-compatible server,
for example Ollama at http://127.0.0.1:11434/v1). Results are appended, so a stopped run resumes.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = {
    "ru": "Напиши текст для веб-страницы с заголовком «{title}». Объём около {n} слов.",
    "en": 'Write the text for a web page titled "{title}". About {n} words.',
}


def target_words(words: int) -> int:
    return int(round(min(max(words, 250), 800) / 50.0) * 50)


def load_env_file(path: str | None) -> None:
    if not path or not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def post(url: str, body: dict, headers: dict, timeout: float = 300) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


class QuotaExhausted(RuntimeError):
    pass


def call_gemini(model: str, prompt: str) -> tuple[str, str, int]:
    key = os.environ["GEMINI_API_KEY"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": 8000}}
    data = post(url, body, {"x-goog-api-key": key})
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []) if not p.get("thought"))
    usage = data.get("usageMetadata", {})
    return text, cand.get("finishReason", ""), int(usage.get("candidatesTokenCount", 0))


def call_openai(base: str, model: str, prompt: str) -> tuple[str, str, int]:
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "max_tokens": 4000,
            "reasoning_effort": "none"}
    data = post(base.rstrip("/") + "/chat/completions", body, {"Authorization": "Bearer local"})
    choice = data["choices"][0]
    return (choice["message"].get("content") or "", choice.get("finish_reason", ""),
            int(data.get("usage", {}).get("completion_tokens", 0)))


CLAUDE_EXE = Path(os.environ.get("APPDATA", "")) / "npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe"
CLAUDE_CWD = Path(os.environ.get("SLOP_CLAUDE_CWD") or Path.home() / "AppData/Local/Temp")


def call_claude_cli(model: str, prompt: str) -> tuple[str, str, int]:
    """Claude through the Claude Code CLI in print mode: the system prompt emptied, no tools, no user
    settings, CLAUDE.md, memory, hooks or MCP. The CLI still adds a short block about the environment
    (date, working directory, OS); nothing in it is about writing style."""
    exe = str(CLAUDE_EXE) if CLAUDE_EXE.exists() else "claude"
    cmd = [exe, "-p", "--safe-mode", "--setting-sources", "", "--tools", "", "--system-prompt", "",
           "--model", model, "--effort", "low", "--no-session-persistence", "--strict-mcp-config",
           "--output-format", "json"]
    r = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True, timeout=900, cwd=CLAUDE_CWD)
    try:
        d = json.loads(r.stdout.decode("utf-8", "replace"))
    except ValueError as e:
        raise RuntimeError(f"claude exit {r.returncode}: {r.stderr.decode('utf-8', 'replace')[:300]}") from e
    if d.get("is_error"):
        msg = str(d.get("result", ""))[:300]
        if "limit" in msg.lower():
            raise QuotaExhausted(msg)
        raise RuntimeError(msg)
    usage = d.get("usage") or {}
    return d.get("result") or "", d.get("stop_reason") or "end_turn", int(usage.get("output_tokens", 0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", choices=sorted(PROMPTS), required=True)
    ap.add_argument("--provider", choices=["gemini", "openai", "claude-cli"], required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:11434/v1")
    ap.add_argument("--rpm", type=float, default=0, help="requests per minute, 0 = no pause")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--env-file", default=None)
    ap.add_argument("--shard", default="", help="I/N: only every N-th title starting at I, saved to its own file")
    args = ap.parse_args()
    load_env_file(args.env_file)

    human = [json.loads(x) for x in (ROOT / "data" / "human" / f"{args.lang}.jsonl").open(encoding="utf-8")]
    if args.limit:
        human = human[: args.limit]
    slug = args.model.replace(":", "-").replace("/", "-")
    ai_dir = ROOT / "data" / "ai"
    out = ai_dir / f"{args.lang}.{slug}.jsonl"
    if args.shard:
        shard, shards = (int(x) for x in args.shard.split("/"))
        human = [d for k, d in enumerate(human) if k % shards == shard]
        out = ai_dir / f"{args.lang}.{slug}.s{shard}.jsonl"
    done = set()
    for path in [ai_dir / f"{args.lang}.{slug}.jsonl", *sorted(ai_dir.glob(f"{args.lang}.{slug}.s*.jsonl"))]:
        if path.exists():
            for line in path.open(encoding="utf-8"):
                try:
                    done.add(json.loads(line)["id"])
                except (ValueError, KeyError):
                    continue
    todo = [d for d in human if d["id"] not in done]
    print(f"{args.model}: {len(done)} done, {len(todo)} to go", flush=True)

    pause = 60.0 / args.rpm if args.rpm else 0.0
    fails = 0
    with out.open("a", encoding="utf-8") as f:
        for i, doc in enumerate(todo, 1):
            prompt = PROMPTS[args.lang].format(title=doc["title"], n=target_words(doc["words"]))
            started = time.time()
            for attempt in range(6):
                try:
                    if args.provider == "gemini":
                        text, finish, tokens = call_gemini(args.model, prompt)
                    elif args.provider == "claude-cli":
                        text, finish, tokens = call_claude_cli(args.model, prompt)
                    else:
                        text, finish, tokens = call_openai(args.base_url, args.model, prompt)
                    break
                except urllib.error.HTTPError as e:
                    detail = e.read().decode("utf-8", "replace")
                    if e.code == 429 and "PerDay" in detail:
                        raise QuotaExhausted(detail[:400]) from e
                    if e.code in (429, 500, 502, 503, 504):
                        time.sleep(min(20 * (attempt + 1), 90))
                        continue
                    print(f"  {doc['id']}: HTTP {e.code} {detail[:200]}", flush=True)
                    text = ""
                    break
                except QuotaExhausted:
                    raise
                except Exception as e:  # network hiccups
                    print(f"  {doc['id']}: {type(e).__name__} {str(e)[:120]}", flush=True)
                    time.sleep(10 * (attempt + 1))
            else:
                text = ""
            if not text.strip():
                fails += 1
                if fails >= 15:
                    print("too many failures, stopping", flush=True)
                    break
                continue
            ms = int((time.time() - started) * 1000)
            f.write(json.dumps({"id": doc["id"], "model": args.model, "prompt": prompt, "text": text,
                                "finish": finish, "tokens": tokens, "ms": ms}, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{i}/{len(todo)}] {ms} ms {tokens} tok {finish}", flush=True)
            wait = pause - (time.time() - started)
            if wait > 0:
                time.sleep(wait)


if __name__ == "__main__":
    try:
        main()
    except QuotaExhausted as e:
        print("daily quota exhausted:", str(e)[:300])
