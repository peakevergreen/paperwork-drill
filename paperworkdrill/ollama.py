"""A small client for a local Ollama server. Standard library only."""
import base64
import json
import urllib.error
import urllib.request


class OllamaError(RuntimeError):
    pass


def call(host, path, payload=None, timeout=600):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(host.rstrip("/") + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise OllamaError(f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:400]}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise OllamaError(f"{type(error).__name__}: {error}") from None


def chat(host, model, content, image=None, think="off", answer_format=None, options=None, timeout=600):
    """Send one message, with an optional image, and return (text, thinking, numbers Ollama reports)."""
    message = {"role": "user", "content": content}
    if image is not None:
        message["images"] = [base64.b64encode(image.read_bytes()).decode("ascii")]
    payload = {"model": model, "messages": [message], "stream": False, "keep_alive": "15m", "options": dict(options or {})}
    if think == "off":
        payload["think"] = False
    elif think == "on":
        payload["think"] = True
    elif think != "default":
        payload["think"] = think  # a level the model understands, such as low or high
    if answer_format is not None:
        payload["format"] = answer_format
    reply = call(host, "/api/chat", payload, timeout)
    said = reply.get("message") or {}
    numbers = {key: reply.get(key) for key in ("total_duration", "load_duration", "prompt_eval_count", "prompt_eval_duration",
                                               "eval_count", "eval_duration", "done_reason")}
    return said.get("content") or "", said.get("thinking") or "", numbers


def version(host):
    return call(host, "/api/version", timeout=10).get("version")


def model_card(host, model):
    """What the server says it has for this model name: digest, size on disk, parameter size, quantization."""
    wanted = {model, model + ":latest"}
    for item in call(host, "/api/tags", timeout=20).get("models", []):
        if item.get("name") in wanted or item.get("model") in wanted:
            details = item.get("details") or {}
            return {"name": item.get("name"), "digest": (item.get("digest") or "")[:12], "disk_bytes": item.get("size"),
                    "parameters": details.get("parameter_size"), "quantization": details.get("quantization_level")}
    return None


def loaded(host):
    """Models in memory right now, with the size Ollama reports for each."""
    return [{"name": item.get("name"), "memory_bytes": item.get("size"), "gpu_bytes": item.get("size_vram"),
             "context": item.get("context_length")} for item in call(host, "/api/ps", timeout=20).get("models", [])]


def unload(host, model):
    try:
        call(host, "/api/generate", {"model": model, "keep_alive": 0}, timeout=60)
    except OllamaError:
        pass
