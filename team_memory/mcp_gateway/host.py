"""Bridge Answering chat turns to the MCP caller without a second model endpoint."""
import json
from contextlib import contextmanager
from threading import Condition, Lock, Thread
from time import monotonic
from uuid import uuid4

import httpx


class Expired(BaseException):
    """Unwind the reader, including optional model-review fallback handlers."""


class HostRun:
    def __init__(self, ttl):
        self.id = uuid4().hex
        self.ttl = ttl
        self.condition = Condition()
        self.serial = Lock()
        self.turn = 0
        self.event = None
        self.reply = None
        self.updated = monotonic()

    def complete(self, packet):
        # Some reviewers run in a thread pool. Present one model call at a time.
        with self.serial, self.condition:
            if monotonic() - self.updated >= self.ttl:
                raise Expired()
            self.turn += 1
            self.reply = None
            self.event = dict(kind='model_request', run_id=self.id, turn=self.turn,
                              messages=packet['messages'], max_tokens=packet['max_tokens'])
            for key in ('response_format', 'stop', 'temperature', 'chat_template_kwargs'):
                if key in packet:
                    self.event[key] = packet[key]
            self.updated = monotonic()
            self.condition.notify_all()
            if not self.condition.wait_for(lambda: self.reply is not None, timeout=self.ttl):
                raise Expired()
            return self.reply

    def work(self, operation):
        try:
            final = dict(kind='result', result=operation(self.complete))
        except Expired:
            final = dict(kind='error', message='User-model run expired')
        except Exception as exc:
            final = dict(kind='error', message=str(exc))
        with self.condition:
            self.event = final
            self.updated = monotonic()
            self.condition.notify_all()

    def advance(self, turn=None, completion=None):
        with self.condition:
            if turn is not None:
                if (not self.event or self.event['kind']!='model_request' or turn!=self.turn
                        or self.reply is not None):
                    raise ValueError('Unexpected or already submitted user-model turn')
                self.reply = completion
                self.updated = monotonic()
                self.condition.notify_all()
            self.condition.wait_for(lambda: self.event is not None and (
                self.event['kind'] != 'model_request' or self.turn != turn))
            return self.event


class HostRuns:
    """One manager per local stdio server and authenticated principal."""
    def __init__(self, ttl=900, limit=16):
        self.ttl, self.limit = ttl, limit
        self.runs = {}
        self.lock = Lock()

    def start(self, operation):
        with self.lock:
            now = monotonic()
            self.runs = {k:r for k,r in self.runs.items() if now-r.updated < self.ttl}
            if len(self.runs) >= self.limit:
                raise ValueError('Too many active user-model runs')
            run = HostRun(self.ttl)
            self.runs[run.id] = run
        Thread(target=run.work, args=(operation,), daemon=True).start()
        return self.output(run, run.advance())

    def resume(self, run_id, turn, completion):
        with self.lock:
            run = self.runs.get(run_id)
        if run is None or monotonic()-run.updated >= self.ttl:
            raise ValueError('Unknown or expired user-model run')
        return self.output(run, run.advance(turn, completion))

    def output(self, run, event):
        if event['kind'] != 'model_request':
            with self.lock:
                self.runs.pop(run.id, None)
        if event['kind'] == 'error':
            raise ValueError(event['message'])
        return event


@contextmanager
def host_llm(tokenizer, complete):
    from llama_index.llms.openai_like import OpenAILike
    from team_memory.answering.generation import guard_request

    def dispatch(request):
        packet = json.loads(request.content)
        text = complete(packet)
        tokens = tokenizer.encode(text, add_special_tokens=False)
        clipped = len(tokens) > packet['max_tokens']
        if clipped:
            text = tokenizer.decode(tokens[:packet['max_tokens']], skip_special_tokens=True)
        choice = dict(index=0, message=dict(role='assistant', content=text),
                      finish_reason='length' if clipped else 'stop')
        return httpx.Response(200, json=dict(id='host-reply', object='chat.completion', created=0,
                                             model='user', choices=[choice]))

    with httpx.Client(transport=httpx.MockTransport(dispatch),
                      event_hooks={'request':[guard_request(tokenizer)]}) as client:
        yield OpenAILike(model='user', api_base='http://session.invalid/v1', api_key='session',
                         is_chat_model=True, is_function_calling_model=False, context_window=32768,
                         tokenizer=tokenizer, max_tokens=1024, max_retries=0, temperature=0,
                         http_client=client, additional_kwargs={})
