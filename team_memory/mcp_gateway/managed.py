"""Common implementation for registered MCP tools and in-process evaluations.

Identity, workspace and expansion are supplied by the trusted server assembly.
The optional explicit source ID is for trusted imports only, never a tool input.
"""
from datetime import datetime, timezone

from team_memory.adapters.base import Failure, request
from team_memory.adapters.legacy import public_source
from team_memory.mcp_gateway.config import READ, WRITE, REVIEW


def managed_tools(gateway, context, *, expand=True):
    def require(caps):
        if (context.workspace_id != gateway.workspace_id or not context.principal_id.strip()
                or not caps.issubset(context.capabilities)):
            raise Failure('FORBIDDEN', 'Workspace or capability denied')

    def send(op, payload, key):
        return gateway.handle(request(op, payload, workspace_id=context.workspace_id,
                                      request_id=key), context=context)

    def add_record(*, text, speaker, location, observed_at=None, source_id=None, output='json'):
        require(READ | WRITE)
        when = observed_at or datetime.now(timezone.utc).isoformat(timespec='seconds')
        source = public_source(dict(owner=context.principal_id, observed_at=when,
                                    source=dict(speaker=speaker, location=location, text=text)), source_id)
        key = 'mcp:' + source['id']
        identity = [context.workspace_id, context.principal_id, key]
        revision = gateway.records.snapshot()['revision']
        # Re-submit the original intent, including its revision. A partially
        # ingested source must resume outstanding comparisons on retry.
        for row in gateway.journal.load('ingest_progress').values():
            if row['identity'] == identity:
                revision = row['payload']['expected_revision']
                break
        return send('gateway.ingest', dict(source=source, idempotency_key=key,
                    expected_revision=revision), 'ingest-' + source['id'])

    def review(*, proposal_id, choice, output='json'):
        require(READ | REVIEW)
        if gateway.managed_updates and context.principal_id != gateway.update_manager:
            raise Failure('FORBIDDEN', 'Only the configured team manager can review')
        snap = gateway.records.snapshot()
        matches = [p['id'] for p in snap['proposals'] if p['id'].startswith(proposal_id)]
        if not proposal_id or len(matches) != 1 or choice not in ('approve','reject'):
            raise Failure('INVALID_INPUT', 'Specify one proposal and approve or reject')
        pid = matches[0]
        key = f'mcp-review:{pid}:{choice}'
        identity = [context.workspace_id, context.principal_id, 'review.apply', key]
        revision = snap['revision']
        for _, commit in gateway.records.chain():
            if commit['identity'] == identity:
                revision = commit['payload']['expected_revision']
                break
        return send('gateway.review', dict(proposal_id=pid, choice=choice,
                    idempotency_key=key, expected_revision=revision), 'review-' + pid)

    def evidence(*, question):
        require(READ)
        from team_memory.answering.evidence_packet import get_evidence
        return get_evidence(gateway, context, question, expand=expand)

    def call(name, **arguments):
        return {'get_evidence': evidence, 'add_record': add_record, 'review': review}[name](**arguments)

    return call
