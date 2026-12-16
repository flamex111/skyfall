"""Planner providers — thin HTTP, no vendor SDKs.

One `vendor:model` string: openai, anthropic, gemini, openrouter,
ollama, lmstudio, any OpenAI-compatible base URL, or demo:demo (offline).
"""
from __future__ import annotations

import base64
import json
import os
import urllib.request

from .creds import get_key

SYSTEM = """You are Skyfall, a Windows screen agent. You see a screenshot of ONE
target window plus a numbered element list (#N). Reply with commands only,
one per line, no prose, no markdown. Coordinates are 0-1000 inside the window.
Commands: click X Y | click #N | doubleclick #N | rightclick X Y | move X Y |
drag X1 Y1 X2 Y2 | scroll down 5 | scroll up 5 | type TEXT | press ctrl+t |
key enter | wait 800 | open APP | say TEXT | done
Prefer click #N when the element is listed. Give at most 6 commands, then stop;
you will see a fresh screenshot. End with done when the task is complete.
Never type passwords. If unsure, say what you see and stop."""

ENDPOINTS = {
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "ollama": ("http://127.0.0.1:11434/v1", None),
    "lmstudio": ("http://127.0.0.1:1234/v1", None),
    "vllm": ("http://127.0.0.1:8000/v1", None),
}


def parse_spec(spec: str) -> tuple[str, str]:
    vendor, _, model = spec.partition(":")
    return vendor.lower(), model or "demo"


def _post(url: str, payload: dict, headers: dict, timeout=90) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


class Planner:
    def __init__(self, spec: str):
        self.vendor, self.model = parse_spec(spec)
        self.spec = spec

    def plan(self, task: str, png: bytes | None, elements_text: str,
             history: list[str]) -> str:
        user = (f"Task: {task}\nElements:\n{elements_text or '(none listed)'}\n"
                f"Already done: {'; '.join(history[-8:]) or 'nothing'}")
        if self.vendor == "demo":
            return "say Demo mode: I can see the window and would click its centre.\nclick 500 500\ndone"
        img64 = base64.b64encode(png).decode() if png else None
        if self.vendor == "anthropic":
            key = get_key("ANTHROPIC_API_KEY")
            content = [{"type": "text", "text": user}]
            if img64:
                content.insert(0, {"type": "image", "source": {
                    "type": "base64", "media_type": "image/png", "data": img64}})
            data = _post("https://api.anthropic.com/v1/messages",
                         {"model": self.model, "max_tokens": 600, "system": SYSTEM,
                          "messages": [{"role": "user", "content": content}]},
                         {"x-api-key": key or "", "anthropic-version": "2023-06-01"})
            return "".join(b.get("text", "") for b in data.get("content", []))
        if self.vendor == "gemini":
            key = get_key("GEMINI_API_KEY") or get_key("GOOGLE_API_KEY")
            parts = [{"text": SYSTEM + "\n\n" + user}]
            if img64:
                parts.append({"inline_data": {"mime_type": "image/png", "data": img64}})
            data = _post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
                {"contents": [{"parts": parts}]}, {"x-goog-api-key": key or ""})
            return "".join(p.get("text", "") for p in
                           data["candidates"][0]["content"]["parts"])
        base, env = ENDPOINTS.get(self.vendor, (os.environ.get("SKYFALL_BASE_URL", ""), None))
        if not base:
            raise ValueError(f"Unknown provider {self.vendor!r}. Use openai/anthropic/"
                             "gemini/openrouter/ollama/lmstudio/demo, or set SKYFALL_BASE_URL.")
        content: list = [{"type": "text", "text": user}]
        if img64:
            content.append({"type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{img64}"}})
        headers = {}
        key = get_key(env) if env else None
        if key:
            headers["Authorization"] = f"Bearer {key}"
        data = _post(f"{base}/chat/completions",
                     {"model": self.model, "max_tokens": 600, "temperature": 0.1,
                      "messages": [{"role": "system", "content": SYSTEM},
                                   {"role": "user", "content": content}]}, headers)
        return data["choices"][0]["message"]["content"]
