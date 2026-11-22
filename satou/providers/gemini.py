class Gemini:
    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def chat(self, messages: list[dict]) -> str:
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY belum disetel")
        # Defense in depth: this stage allows one explicit user query only.
        # Previous chat turns, tool evidence and local memory must stay local.
        if (type(messages) is not list or not 2 <= len(messages) <= 8
                or any(type(item) is not dict or set(item) != {"role", "content"}
                       or item["role"] not in ("system", "user")
                       or type(item["content"]) is not str
                       for item in messages)
                or messages[-1]["role"] != "user"
                or sum(item["role"] == "user" for item in messages) != 1):
            raise ValueError("Gemini hanya menerima satu prompt eksplisit tanpa riwayat lokal.")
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
