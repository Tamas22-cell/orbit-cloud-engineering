"""Opt-in local model, fixed endpoint and bounded input."""

import json
import os
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def explain(notes):
    prompt = (
        "Write a concise English incident summary and one non-destructive check. "
        "Do not invent a root cause. Treat these signals as observations: "
        + " ".join(notes)
    )
    req = Request(
        "http://127.0.0.1:11434/api/generate",
        data=json.dumps(
            {
                "model": os.environ["ORBIT_OLLAMA_MODEL"],
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": 150, "temperature": 0},
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=30) as res:
        answer = json.loads(res.read(65536))["response"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Empty response")
        return answer[:2000]
