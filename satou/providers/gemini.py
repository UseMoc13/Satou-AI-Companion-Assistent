class Gemini:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def chat(self, messages: list[dict]) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY belum disetel")
        try:
            from google import genai
        except ImportError as exc:
            raise RuntimeError("Install requirements-cloud.txt untuk Gemini") from exc
        client = genai.Client(api_key=self.api_key)
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        transcript = "\n".join(f'{m["role"]}: {m["content"]}' for m in messages if m["role"] != "system")
        reply = client.models.generate_content(model=self.model,
                                                contents=transcript,
                                                config={"system_instruction": system})
        if not reply.text:
            raise RuntimeError("Gemini response kosong")
        return reply.text
