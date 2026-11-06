from satou.core.persona import system_prompt
from satou.core.router import route
from satou.providers.gemini import Gemini
from satou.providers.ollama import Ollama, ProviderError
from satou.memory.store import MemoryStore
from satou.settings import Settings
from satou.tools.clock import local_clock_reply

class Assistant:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.local = Ollama(settings.ollama_url, settings.timeout)
        self.cloud = Gemini(settings.gemini_key, settings.gemini_model)
        self.memory = MemoryStore(settings.data_dir / 'satou.db')
        self.history = []

    def reply(self, text: str) -> tuple[str, str]:
        backend, prompt = route(text, self.settings.enable_cloud)
        if not prompt:
            raise ValueError('Pesan kosong')
        # Only ordinary local requests, never explicit !fast / !cloud overrides.
        # Clock reads the host OS and cannot hallucinate the current time.
        if prompt == text.strip():
            clock_answer = local_clock_reply(prompt)
            if clock_answer is not None:
                self.history += [
                    {'role': 'user', 'content': prompt},
                    {'role': 'assistant', 'content': clock_answer},
                ]
                self.history = self.history[-24:]
                if self.settings.conversation_log:
                    self.memory.log('user', prompt)
                    self.memory.log('assistant', clock_answer)
                return clock_answer, 'system-clock'
        context = self.memory.search(prompt)
        msgs = ([{'role':'system','content':system_prompt(self.settings.name, context)}]
                + self.history[-12:] + [{'role':'user','content':prompt}])
        if backend == 'cloud':
            if not self.settings.enable_cloud:
                raise ValueError('Cloud dinonaktifkan. Set SATOU_ENABLE_CLOUD=true untuk !cloud')
            if not self.settings.gemini_key:
                raise ValueError('GEMINI_API_KEY belum tersedia; tidak ada data dikirim ke cloud')
            answer = self.cloud.chat(msgs)
        else:
            model = self.settings.fast_model if backend == 'fast' else self.settings.chat_model
            answer = self.local.chat(model, msgs, num_ctx=self.settings.num_ctx, max_tokens=self.settings.max_tokens, keep_alive=self.settings.keep_alive)
            if self.settings.profile:
                stats = self.local.last_stats
                convert = lambda key: stats.get(key, 0) / 1_000_000_000
                print(f"[Profile] Ollama {model}: load={convert('load_duration'):.2f}s, prompt={convert('prompt_eval_duration'):.2f}s, generate={convert('eval_duration'):.2f}s, output={stats.get('eval_count',0)} tokens")
        self.history += [{'role':'user','content':prompt},{'role':'assistant','content':answer}]
        self.history = self.history[-24:]
        if self.settings.conversation_log:
            self.memory.log('user', prompt)
            self.memory.log('assistant', answer)
        return answer, backend
