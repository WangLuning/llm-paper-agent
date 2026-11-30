import json
import re
import urllib.request

from paper_agent.config import OLLAMA_TIMEOUT_SECONDS


OLLAMA_API = "http://127.0.0.1:11434/api/chat"

THINK_BLOCK = re.compile(
    r"<think>.*?</think>",
    re.DOTALL | re.IGNORECASE,
)


def call_ollama(
    model,
    prompt,
    json_mode=True,
    num_ctx=None,
    timeout=OLLAMA_TIMEOUT_SECONDS,
):
    """
    Send a single-turn chat request to the local Ollama server.

    num_ctx must be set for long prompts: without it Ollama uses
    its small default context window and silently truncates input.
    """

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "stream": False,
    }

    if json_mode:
        payload["format"] = "json"

    if num_ctx:
        payload["options"] = {
            "num_ctx": num_ctx,
        }

    data = json.dumps(
        payload,
        ensure_ascii=False,
    ).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_API,
        data=data,
        headers={
            "Content-Type": "application/json"
        },
    )

    with urllib.request.urlopen(
        request,
        timeout=timeout,
    ) as response:

        result = json.loads(
            response.read()
        )

    content = result[
        "message"
    ]["content"]

    if json_mode:
        return json.loads(content)

    return THINK_BLOCK.sub("", content).strip()
