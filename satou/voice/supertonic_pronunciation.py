"""Small speech-only clarity hints; original answer and memory never change."""


def pronunciation_text(text, language, settings):
    character = getattr(settings, "character_id", "")
    if language == "id" and character in {"satou", "capri"}:
        name = character.title()
        if text.casefold() in {f"namaku {name}.".casefold(),
                              f"namaku, {name}.".casefold()}:
            # The owner found the expanded Capri sentence intelligible.
            # Keep the Satou cue unchanged until evidence supports a change.
            return "Nama saya Capri." if character == "capri" else f"Namaku, {name}."
    return text
