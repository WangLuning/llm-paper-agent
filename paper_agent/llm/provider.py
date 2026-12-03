import json
import os
import urllib.error
import urllib.request

from paper_agent.config import (
    ANALYST_NUM_CTX,
    CLASSIFIER_NUM_CTX,
    OPENAI_TIMEOUT_SECONDS,
    get_llm_models,
    get_llm_provider,
)
from paper_agent.llm.ollama import call_ollama


def get_openai_api_key():
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not key and os.name == "nt":
        # An already-open shell can predate a change to the user environment.
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as registry:
                value, _ = winreg.QueryValueEx(registry, "OPENAI_API_KEY")
        except FileNotFoundError:
            pass
        else:
            if isinstance(value, str):
                key = value.strip()
    if not key:
        raise ValueError("Set OPENAI_API_KEY to use the OpenAI provider")
    return key


def call_openai(model, prompt, *, json_mode):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "store": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {get_openai_api_key()}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=OPENAI_TIMEOUT_SECONDS) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        error.close()
        raise RuntimeError(
            f"OpenAI request for {model} failed with HTTP {error.code}"
        ) from error

    choice = result["choices"][0]
    content = choice["message"].get("content")
    if choice["finish_reason"] != "stop" or not content:
        raise ValueError("OpenAI returned an incomplete or empty response")
    return json.loads(content) if json_mode else content.strip()


def call_model(prompt, *, classifier=False, json_mode=True):
    provider = get_llm_provider()
    classifier_model, analyst_model = get_llm_models(provider)
    model = classifier_model if classifier else analyst_model
    if provider == "openai":
        return call_openai(model, prompt, json_mode=json_mode)

    num_ctx = CLASSIFIER_NUM_CTX if classifier else ANALYST_NUM_CTX
    return call_ollama(model, prompt, json_mode=json_mode, num_ctx=num_ctx)
