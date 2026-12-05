"""Plain-text views of gateway results for the model and the user reading the tool output.

Citation numbers follow first use in the answer; every number maps to exactly one
evidence item, with its source metadata and quote, so the reader can check each claim.
"""
import re

OUTCOME = {
    'answered': '답변', 'conditional': '조건별 답변', 'conflict': '기록 충돌',
    'abstained': '답변 보류 (근거 부족)', 'needs_clarification': '질문 확인 필요',
}
STATUS = {'informational': '참고', 'pending': '검토 대기', 'approved': '승인됨',
          'rejected': '거절됨', 'review_conflict': '검토 충돌'}
KIND = {'coexist': '공존', 'conflict': '충돌', 'correction': '정정', 'reconsider': '재검토'}


INLINE_CITATION = re.compile(r'\s*\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]')


def review_state(quote):
    """'snapshot=..; proposal=..; kind=correction; status=pending; ...' -> readable line."""
    f = dict(part.split('=', 1) for part in quote.split('; ') if '=' in part)
    if 'proposal' not in f:
        return quote
    line = f'{KIND.get(f.get("kind"), f.get("kind", "?"))} 제안 {f["proposal"][:8]}: {STATUS.get(f.get("status"), f.get("status", "?"))}'
    if f.get('reviewer'):
        line += f' (검토자 {f["reviewer"]})'
    if f.get('decided_at') not in (None, 'unknown', 'None'):
        line += f', 결정 {f["decided_at"][:10]}'
    return line


def evidence_line(number, e):
    if e['kind'] == 'official_history':
        return f'[{number}] 공식 검토 이력 — {e["quote"]}'
    if e['kind'] == 'review_state':
        return f'[{number}] 검토 상태 — {review_state(e["quote"])}'
    meta = ', '.join(x for x in (e.get('speaker'), (e.get('observed_at') or '')[:10], e.get('location')) if x)
    cond = f'  (조건: {"; ".join(e["conditions"])})' if e.get('conditions') else ''
    return f'[{number}] {meta}: "{e["quote"]}"{cond}  — source {str(e.get("source_id"))[:12]}'


def answer(data):
    bundle, ans = data['bundle'], data['answer']
    evidence = {e['id']: e for e in bundle['evidence']}
    numbers = {}
    lines = [f'[{OUTCOME.get(ans["outcome"], ans["outcome"])}] snapshot {ans["snapshot_id"][:12]}']
    for c in ans['claims']:
        refs = ''.join(f'[{numbers.setdefault(i, len(numbers) + 1)}]' for i in c['evidence_ids'] if i in evidence)
        cond = f' (조건: {"; ".join(c["conditions"])})' if c.get('conditions') else ''
        # The model's own [n] markers number the reader's packet; show only ours, which match the list below.
        body = INLINE_CITATION.sub('', c['text']).strip()
        lines.append(f'- {body}{cond} {refs}'.rstrip())
    if ans.get('reason'):
        lines.append(f'사유: {ans["reason"]}')
    if numbers:
        lines.append('근거')
        lines += [evidence_line(n, evidence[i]) for i, n in sorted(numbers.items(), key=lambda kv: kv[1])]
    for u in ans.get('unattributed') or []:
        t = u['text'] if len(u['text']) <= 300 else u['text'][:300] + '…'
        lines.append(f'근거 없는 문장 (검증 안 됨): {t}')
    if bundle.get('unresolved_proposal_ids'):
        lines.append('검토 중인 제안: ' + ', '.join(p[:8] for p in bundle['unresolved_proposal_ids']))
    return '\n'.join(lines)


def search(bundle):
    if not bundle['evidence']:
        return '찾은 근거 없음'
    return '\n'.join([f'근거 {len(bundle["evidence"])}개 (snapshot {bundle["snapshot"]["id"][:12]})'] +
                     [evidence_line(n, e) for n, e in enumerate(bundle['evidence'], 1)])


def source(s):
    head = ', '.join(x for x in (s['speaker'], s['observed_at'][:10], s['location'], 'owner ' + s['owner']) if x)
    return f'source {s["id"]}\n{head}\n\n{s["text"]}'


def proposals(rows):
    if not rows:
        return '제안 없음'
    out = []
    for p in rows:
        c = p['candidate']
        out.append(f'- {p["id"][:12]} [{KIND.get(c["kind"], c["kind"])}, {STATUS.get(p["status"], p["status"])}, '
                   f'검토자 {p["reviewer"]}]\n  이전: "{c["previous"]["quote"]}"\n  새 기록: "{c["incoming"]["quote"]}"\n'
                   f'  이유: {c["reason"]}')
    return '\n'.join(out)
