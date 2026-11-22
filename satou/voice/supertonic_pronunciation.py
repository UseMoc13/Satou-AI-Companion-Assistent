"""Small speech-only clarity hints; original answer and memory never change."""


def pronunciation_text(text, language, settings):
    character = getattr(settings, "character_id", "")
    if language == "id" and character in {"satou", "capri"}:
        name = character.title()
        if text.casefold() == f"namaku {name}.".casefold():
            # A punctuation cue gives the model a word/prosody boundary.
            # This is a best-effort hint, not a guarantee of correct phonemes.
            return f"Namaku, {name}."
    return text
