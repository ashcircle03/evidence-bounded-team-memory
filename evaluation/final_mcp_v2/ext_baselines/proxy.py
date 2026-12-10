"""Local OpenAI-compatible forwarding proxy for Qwen3-8B external baseline runs.

Injects Qwen3 `enable_thinking=False` and deterministic decoding defaults while
recording exact prompt/completion token usage and per-call latency for both
sync (`mem0`) and async (`graphiti`) OpenAI SDK clients.
"""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import httpx


class UsageProxy:
    """Thread-safe forwarding proxy wrapping a local vLLM `/v1` server."""

    def __init__(
        self,
        upstream_v1_url: str,
        *,
        forced_model: str = 'Qwen3-8B',
        max_tokens: int = 2048,
        timeout: float = 300.0,
    ):
        self.upstream = upstream_v1_url.rstrip('/')
        self.forced_model = forced_model
        self.max_tokens = max_tokens
        self.timeout = timeout
        self._thread_local = threading.local()
        self.lock = threading.Lock()
        self.stage = 'seed'
        self.records: list[dict] = []
        self._server: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port: int | None = None

    def reset_records(self, stage: str = 'seed') -> None:
        with self.lock:
            self.records = []
            self.stage = stage

    def set_stage(self, stage: str) -> None:
        with self.lock:
            self.stage = stage

    def snapshot_records(self) -> list[dict]:
        with self.lock:
            return list(self.records)

    @property
    def base_url(self) -> str:
        if self.port is None:
            raise RuntimeError('Proxy server is not started')
        return f'http://127.0.0.1:{self.port}/v1'

    def _http(self) -> httpx.Client:
        cli = getattr(self._thread_local, 'client', None)
        if cli is None:
            cli = httpx.Client(trust_env=False, timeout=self.timeout)
            self._thread_local.client = cli
        return cli

    def start(self) -> str:
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, format, *args):  # noqa: A002
                return

            def _forward(self, method: str) -> None:
                length = int(self.headers.get('Content-Length') or 0)
                raw = self.rfile.read(length) if length > 0 else b''
                path = self.path
                if path.startswith('/v1/'):
                    target_path = path[3:]
                elif path == '/v1':
                    target_path = ''
                else:
                    target_path = path
                url = proxy.upstream + target_path

                with proxy.lock:
                    stage = proxy.stage

                is_chat = target_path.rstrip('/').endswith('/chat/completions')
                body_bytes = raw
                if is_chat and raw:
                    payload = json.loads(raw.decode('utf-8'))
                    payload['model'] = proxy.forced_model
                    payload['temperature'] = 0
                    payload.setdefault('seed', 42)
                    if 'max_completion_tokens' in payload:
                        mct = payload.pop('max_completion_tokens')
                        if mct is not None and payload.get('max_tokens') is None:
                            payload['max_tokens'] = min(int(mct), proxy.max_tokens)
                    if payload.get('max_tokens') is None:
                        payload['max_tokens'] = proxy.max_tokens
                    else:
                        payload['max_tokens'] = min(int(payload['max_tokens']), proxy.max_tokens)
                    ctk = dict(payload.get('chat_template_kwargs') or {})
                    ctk['enable_thinking'] = False
                    payload['chat_template_kwargs'] = ctk
                    body_bytes = json.dumps(payload, ensure_ascii=False).encode('utf-8')

                fwd_headers = {}
                for k in ('Authorization', 'Content-Type', 'Accept'):
                    v = self.headers.get(k)
                    if v is not None:
                        fwd_headers[k] = v
                if is_chat:
                    fwd_headers['Content-Type'] = 'application/json'

                t0 = time.monotonic()
                resp = proxy._http().request(method, url, headers=fwd_headers, content=body_bytes if raw else None)
                elapsed = time.monotonic() - t0
                resp_bytes = resp.content

                if is_chat:
                    body = {}
                    if resp.status_code == 200:
                        try:
                            body = json.loads(resp_bytes.decode('utf-8'))
                        except Exception:
                            body = {}
                    usage = body.get('usage') or {}
                    with proxy.lock:
                        proxy.records.append(dict(
                            event=stage,
                            status=resp.status_code,
                            seconds=elapsed,
                            completion=body.get('choices', []),
                            prompt_tokens=usage.get('prompt_tokens'),
                            completion_tokens=usage.get('completion_tokens'),
                        ))

                self.send_response(resp.status_code)
                ctype = resp.headers.get('content-type', 'application/json')
                self.send_header('Content-Type', ctype)
                self.send_header('Content-Length', str(len(resp_bytes)))
                self.end_headers()
                if method != 'HEAD':
                    self.wfile.write(resp_bytes)

            def do_GET(self):  # noqa: N802
                self._forward('GET')

            def do_POST(self):  # noqa: N802
                self._forward('POST')

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.base_url

    def close(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
