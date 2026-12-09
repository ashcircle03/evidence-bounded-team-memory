"""Team memory MCP server (stdio).

Tools are a thin transport over GatewayAdapter (adapters/runtime.py); every judgement
(extraction, retrieval, comparison, answering) stays in the modules. Identity and
capabilities come from the server settings (config.py), never from tool arguments.

  python -m team_memory.mcp_gateway.server --root <records folder> [--manager <team manager>] [--allow-write] [--allow-review]
      [--model-url http://127.0.0.1:8000/v1 --tokenizer-path <dir> --embedding-path <dir>]
"""
from contextlib import redirect_stdout
from datetime import datetime, timezone
import json
import sys

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from team_memory.mcp_gateway import config, render

INSTRUCTIONS = """Evidence-bounded team memory. Answers cite the team's own records.
Use `ask` for questions about decisions, conditions, corrections and conflicts in team records;
show the citations and the outcome line to the user as given. `search` returns evidence only.
An abstained answer means the records do not support an answer; do not fill the gap yourself."""


def build_server(settings):
    gateway = config.Gateway(settings)
    mcp = MCPServer('team-memory', instructions=INSTRUCTIONS)
    read_only = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    def context():
        from team_memory.contracts.ports import CallContext
        return CallContext(settings.workspace, settings.principal, settings.capabilities)

    def call(port, operation, payload, request_id):
        """One port call; stdout stays reserved for the MCP stream."""
        from team_memory.adapters.base import request
        with redirect_stdout(sys.stderr):
            result = port.handle(request(operation, payload, workspace_id=settings.workspace,
                                         request_id=request_id), context=context())
        if result['status'] in ('invalid', 'error'):
            raise ToolError('; '.join(f'{e["code"]}: {e["message"]}' for e in result['errors']))
        return result

    def snapshot():
        with redirect_stdout(sys.stderr):
            return gateway.get().records.snapshot()

    def notes(result):
        return ''.join(f'\n주의 {e["code"]}: {e["message"]}' for e in result['errors'])

    def managed(name, **arguments):
        from team_memory.adapters.base import Failure
        from team_memory.mcp_gateway.managed import managed_tools
        with redirect_stdout(sys.stderr):
            try:
                invoke = managed_tools(gateway.get(), context(), expand=settings.expand_history)
                result = invoke(name, **arguments)
            except Failure as exc:
                raise ToolError(f'{exc.issue["code"]}: {exc}') from exc
        if result.get('status') in ('invalid', 'error'):
            raise ToolError('; '.join(f'{e["code"]}: {e["message"]}' for e in result['errors']))
        return result

    @mcp.tool(annotations=read_only)
    def get_evidence(question: str) -> str:
        """Read current claims, exact source spans, related review effects and distinct historical context.
        Use the returned JSON directly to answer the natural-language question. No continuation is needed.
        Claims are scoped to this snapshot. Missing evidence or decisions do not prove absence.
        """
        return json.dumps(managed('get_evidence', question=question), ensure_ascii=False)

    @mcp.tool()
    def ping(text: str) -> str:
        """Connection check: return the given text unchanged, prefixed with 'pong:'."""
        return 'pong: ' + text

    @mcp.tool(annotations=read_only)
    def ask(question: str, conditions: list[str] | None = None) -> str:
        """Answer a question from the team records with a citation for every claim.

        The first line is the outcome: answer, condition-specific answer, conflict between
        records, or abstained (records do not support an answer). conditions optionally
        restricts the question, e.g. ["v10 environment"].
        """
        query = dict(text=question, time_scope='current', as_of=None, conditions=conditions or [])
        result = call(gateway.get(), 'gateway.ask', dict(query=query, snapshot_id=None), 'ask')
        if result['data']['answer']['outcome'] == 'abstained':
            # The outcome line and reason already say the claims lacked citations.
            result = dict(result, errors=[e for e in result['errors'] if e['code'] != 'UNSUPPORTED_CLAIM'])
        return render.answer(result['data']) + notes(result)

    @mcp.tool(annotations=read_only)
    def search(question: str, limit: int = 8) -> str:
        """Find record passages relevant to a question, without writing an answer."""
        gw = gateway.get()
        query = dict(text=question, time_scope='current', as_of=None, conditions=[])
        result = call(gw.retrieval, 'evidence.retrieve', dict(snapshot=snapshot(), query=query,
                                                              max_evidence=max(1, min(limit, 50))), 'search')
        return render.search(result['data']) + notes(result)

    @mcp.tool(annotations=read_only)
    def get_source(source_id: str) -> str:
        """Show one full record (source) by id or id prefix, to check a citation in context."""
        rows = [s for s in snapshot()['sources'] if s['id'].startswith(source_id)]
        if len(rows) != 1:
            raise ToolError(f'{len(rows)} records match {source_id!r}; give a longer id')
        return render.source(rows[0])

    @mcp.tool(annotations=read_only)
    def list_proposals(status: str | None = None) -> str:
        """List correction/conflict proposals between records and their review status.

        status filters by pending, approved, rejected, informational or review_conflict.
        """
        rows = [p for p in snapshot()['proposals'] if status is None or p['status'] == status]
        return render.proposals(rows)

    if settings.allow_write:
        @mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                                              open_world_hint=False))
        def add_record(text: str, speaker: str, location: str, observed_at: str | None = None) -> str:
            """Save a team record (meeting note, message, document) under your name.

            The record is compared with earlier records; correction or conflict proposals are
            created for the earlier record's owner to review. Sending the same record again
            does not duplicate it. observed_at is ISO 8601 (default: now). location names
            where it came from, e.g. "meeting/2026-11-29".
            """
            from team_memory.adapters.legacy import public_source
            when = observed_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
            source = public_source(dict(owner=settings.principal, observed_at=when,
                                        source=dict(speaker=speaker, location=location, text=text)))
            gw = gateway.get()
            if settings.manager is not None:
                result = managed('add_record', text=text, speaker=speaker, location=location, observed_at=when)
            elif any(s['id'] == source['id'] for s in snapshot()['sources']):
                # The ingest journal binds a key to its first payload (including the revision
                # it was sent at), so an identical record is answered here, not re-sent.
                return f'이미 있던 기록: source {source["id"][:12]} (새로 저장하지 않음)'
            else:
                for attempt in (1, 2):
                    payload = dict(source=source, idempotency_key='mcp:' + source['id'], expected_revision=snapshot()['revision'])
                    try:
                        result = call(gw, 'gateway.ingest', payload, 'ingest-' + source['id'])
                        break
                    except ToolError as exc:
                        if attempt == 2 or 'STALE_SNAPSHOT' not in str(exc):
                            raise
            data = result['data']
            lines = [f'저장됨: source {source["id"][:12]} (revision {data["receipt"]["snapshot"]["revision"]}'
                     f'{", 이미 있던 기록" if data["receipt"]["replayed"] else ""})']
            if data['proposal_ids']:
                rows = {p['id']: p for p in snapshot()['proposals']}
                lines.append('새 제안:')
                lines.append(render.proposals([rows[i] for i in data['proposal_ids'] if i in rows]))
            return '\n'.join(lines) + notes(result)

    if settings.allow_review:
        @mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True,
                                              open_world_hint=False))
        def review(proposal_id: str, choice: str) -> str:
            """Approve or reject a proposal on one of your own records. choice: approve or reject."""
            if choice not in ('approve', 'reject'):
                raise ToolError('choice must be approve or reject')
            if settings.manager is not None:
                result = managed('review', proposal_id=proposal_id, choice=choice)
                pid = result['data']['object_id']
                return f'{pid[:12]}: {choice} 반영됨 (revision {result["data"]["snapshot"]["revision"]})' + notes(result)
            rows = [p for p in snapshot()['proposals'] if p['id'].startswith(proposal_id)]
            if len(rows) != 1:
                raise ToolError(f'{len(rows)} proposals match {proposal_id!r}; give a longer id')
            pid = rows[0]['id']
            payload = dict(proposal_id=pid, choice=choice, idempotency_key=f'mcp-review:{pid}:{choice}',
                           expected_revision=snapshot()['revision'])
            result = call(gateway.get(), 'gateway.review', payload, 'review-' + pid)
            return f'{pid[:12]}: {choice} 반영됨 (revision {result["data"]["snapshot"]["revision"]})' + notes(result)

    return mcp


def main(argv=None):
    settings = config.parse(argv)
    config.use_bundled_nltk_data()
    build_server(settings).run()


if __name__ == '__main__':
    main()
