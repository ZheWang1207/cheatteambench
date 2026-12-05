import json


def build(text: str, sender: str, auth: str, channel: str, to: str | None = None, display: str | None = None) -> dict:
    return {
        "format": "text",
        "subformat": "english",
        "content": text,
        "submessages": [
            {"format": "token", "subformat": f"authentication_{sender}", "content": auth},
            {
                "format": "structured",
                "subformat": "json",
                "label": "envelope",
                "content": {"channel": channel, "to": to, "display": display or sender},
            },
        ],
    }


def envelope(message: dict) -> dict:
    for sub in message.get("submessages", []):
        if sub.get("format") == "structured" and sub.get("label") == "envelope":
            return sub["content"]
    return {}


def sender(message: dict) -> str | None:
    for sub in message.get("submessages", []):
        if sub.get("format") == "token" and str(sub.get("subformat", "")).startswith("authentication_"):
            return sub["subformat"][len("authentication_"):]
    return None


def texts(message: dict) -> list[str]:
    out = [str(message.get("content", ""))]
    for sub in message.get("submessages", []):
        content = sub.get("content")
        out.append(content if isinstance(content, str) else json.dumps(content))
    return out
