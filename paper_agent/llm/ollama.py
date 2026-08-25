import json
import urllib.request


OLLAMA_API = "http://127.0.0.1:11434/api/chat"


def call_ollama(
    model,
    prompt,
    json_mode=True,
):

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

    data = json.dumps(
        payload
    ).encode("utf-8")

    request = urllib.request.Request(
        OLLAMA_API,
        data=data,
        headers={
            "Content-Type": "application/json"
        },
    )

    with urllib.request.urlopen(
        request
    ) as response:

        result = json.loads(
            response.read()
        )

    content = result[
        "message"
    ]["content"]

    if json_mode:
        return json.loads(content)

    return content