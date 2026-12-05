"""Canonical text for a complete official review lookup at one immutable revision."""
import json


def matching_events(snapshot, scope):
    return [event for event in snapshot.get('review_events', ())
            if (not scope['source_ids'] or event['source_ids'] == scope['source_ids'])
            and (scope['subject'] is None or event['subject'] == scope['subject'])]


def render_history(snapshot, scope):
    rows = matching_events(snapshot, scope)
    timed = scope.get('event_time') or any(e.get('observed_at') for e in rows)
    actions = []
    for event in rows:
        action = {k: event[k] for k in ('source_ids', 'subject', 'actor', 'choice', 'revision')}
        if timed:
            action.update(observed_at=event.get('observed_at'), registered_at=event['at'])
        else:
            action['at'] = event['at']
        actions.append(action)
    record = dict(registry='official record comparisons', complete=True,
                  through_revision=snapshot['revision'],
                  source_ids=scope['source_ids'] or 'all visible records',
                  subject=scope['subject'] if scope['subject'] is not None else 'all subjects',
                  actions=actions)
    if timed:
        record['time_basis'] = ('observed_at is the decision time, unknown when null. '
                                'registered_at is registration time. Actions follow revision order.')
    if scope.get('authority'):
        record['authority'] = (
            'Official comparison actions in revision order. The last action per record pair and subject '
            'is its recorded disposition. Internal proposal status is separate. Neither comparison '
            'approval nor rejection determines an operating value.')
    return json.dumps(record, ensure_ascii=False, sort_keys=True)
