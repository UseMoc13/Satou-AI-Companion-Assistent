"""Explicit overrides are deterministic; automatic routing is deliberately conservative."""
def route(text: str, cloud_enabled: bool = False) -> tuple[str, str]:
    raw = text.strip()
    if raw.startswith("!fast "):
        return "fast", raw[6:].strip()
    if raw.startswith("!local "):
        return "chat", raw[7:].strip()
    if raw.startswith("!cloud "):
        return "cloud", raw[7:].strip()
    # Keep normal conversations local by default. No silent remote disclosure.
    return ("chat", raw)
