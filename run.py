#!/usr/bin/env python3
"""Run one command on every bot workspace. Server-side: no browser involved.

Usage:  python3 run.py "اكتب ٣ أفكار لفيديو"
Env:    GEMINI_API_KEY  (optional; without it the bot answers in demo mode)
"""
import json, os, sys, time, urllib.request, pathlib

ROOT = pathlib.Path(__file__).resolve().parent
BOTS = ROOT / "bots"
MODEL = os.environ.get("BOT_MODEL", "gemini-4-hydrogen")
API = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % MODEL


def system_for(name: str, persona: str) -> str:
    base = f"انت بوت اسمك {name}. بيوصلك أمر، بتنفّذه وترجع بالنتيجة على طول، من غير مقدمات."
    return f"{base} شخصيتك في الكلام: {persona}." if persona else base


def call_gemini(key: str, system: str, command: str) -> str:
    body = json.dumps({
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": command}]}],
        "generationConfig": {"temperature": 0.8, "maxOutputTokens": 1024},
    }).encode()
    req = urllib.request.Request(API, data=body, headers={"content-type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=60) as res:
        payload = json.load(res)
    parts = (payload.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()


def main() -> int:
    command = " ".join(sys.argv[1:]).strip()
    if not command:
        command = (ROOT / "inbox" / "command.txt").read_text("utf-8").strip() if (ROOT / "inbox" / "command.txt").exists() else ""
    if not command:
        print("مفيش أمر. مرّر الأمر كوسيط أو حطه في inbox/command.txt")
        return 2

    key = os.environ.get("GEMINI_API_KEY", "").strip()
    out = []
    for folder in sorted(p for p in BOTS.iterdir() if p.is_dir()):
        name = folder.name
        persona_file = folder / "persona.txt"
        persona = persona_file.read_text("utf-8").strip() if persona_file.exists() else ""
        started = time.time()
        try:
            if key:
                text = call_gemini(key, system_for(name, persona), command)
                status = "done"
            else:
                text = f"استلمت الأمر: «{command}»\n(رد تجريبي من {name} — مفيش مفتاح على السيرفر)"
                status = "demo"
        except Exception as error:  # noqa: BLE001
            text, status = f"فشل: {error}", "failed"
        (folder / "last-result.txt").write_text(text, "utf-8")
        out.append({"bot": name, "status": status, "seconds": round(time.time() - started, 2), "result": text})
        print(f"[{status}] {name}: {text.splitlines()[0][:80]}")

    report = {"command": command, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "results": out}
    (ROOT / "outbox").mkdir(exist_ok=True)
    target = ROOT / "outbox" / f"result-{int(time.time())}.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf-8")
    print(f"النتيجة اتكتبت في {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
