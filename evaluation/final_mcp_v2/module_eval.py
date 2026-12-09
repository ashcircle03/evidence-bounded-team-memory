"""Component-level (Modules 1-7) evaluation on frozen held-out test_v2 traces."""
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent


def read_jsonl(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def main():
    test_rows = {r['id']: r for r in read_jsonl(BASE / 'test_v2.jsonl')}
    outcomes = read_jsonl(BASE / 'test_v2_eval' / 'outcomes.jsonl')
    out_by_key = {(r['case'], r['arm']): r for r in outcomes}
    user_claims = read_jsonl(BASE / 'user_v2_claims' / 'outcomes.jsonl')
    user_full = read_jsonl(BASE / 'user_v2_full' / 'outcomes.jsonl')
    hist4 = read_jsonl(BASE / 'hist4' / 'outcomes.jsonl')

    arms = ['B0', 'B1', 'B2', 'M1v2', 'M2v2']
    summary = {}

    # ------------------------------------------------------------------
    # Module 1: Write-Side History Candidate Search (history.search)
    # ------------------------------------------------------------------
    m1 = defaultdict(int)
    # ------------------------------------------------------------------
    # Module 2: Document-Level Conflict Screening (SCREEN across all arms)
    # ------------------------------------------------------------------
    m2 = {a: Counter() for a in arms}
    # ------------------------------------------------------------------
    # Module 3: Zero-Extraction Sentence-Span Grounding (SELECT_SENT)
    # ------------------------------------------------------------------
    m3 = Counter()
    # ------------------------------------------------------------------
    # Module 4: Read-Side Pure Hybrid Retrieval (evidence.retrieve @ A2)
    # ------------------------------------------------------------------
    m4_by_cat = defaultdict(Counter)
    m4_totals = Counter()
    # ------------------------------------------------------------------
    # Module 5: Read-Side Sentence Evidence Selector (_select)
    # ------------------------------------------------------------------
    m5 = Counter()
    # ------------------------------------------------------------------
    # Module 6: Bidirectional State Graph & 15-Failure Attribution
    # ------------------------------------------------------------------
    fail_attr = Counter()
    # ------------------------------------------------------------------
    # Module 7 / Cost Profile: Per-stage LLM calls & tokens
    # ------------------------------------------------------------------
    cost = {a: defaultdict(lambda: [0, 0]) for a in arms}  # [calls, tokens]

    for cid in sorted(test_rows):
        row = test_rows[cid]
        d_all = json.load(gzip.open(BASE / 'fmV2Test1' / 'output' / f'{cid}.json.gz'))
        n_priors = len(row['priors'])
        updates = row['updates']
        reg = row['regime']
        cat = row['category']

        # Per-arm call/token profile + Module 2 Screening comparison
        for a in arms:
            arm_d = d_all[a]
            for c in arm_d['calls']:
                ev = c['event']
                tok = (c.get('prompt_tokens') or 0) + (c.get('completion_tokens') or 0)
                if not ev.startswith('aux_'):
                    if ev == 'seed':
                        grp = 'seed'
                    elif ev in ('screen', 'register'):
                        grp = 'write_stage'
                    elif ev in ('current', 'secondary'):
                        grp = 'read_stage'
                    else:
                        grp = ev
                    cost[a][grp][0] += 1
                    cost[a][grp][1] += tok

            if a in ('B0', 'B1', 'B2'):
                step_t = arm_d.get('step_targets', [])
                assert len(step_t) == len(updates), (cid, a)
                for upd, pairs in zip(updates, step_t):
                    pred_sids = {s for s, _ in pairs}
                    gold_sids = {upd['target_sid']} if upd['decision'] != 'none' and upd.get('target_sid') else set()
                    tp = len(pred_sids & gold_sids)
                    fp = len(pred_sids - gold_sids)
                    fn = len(gold_sids - pred_sids)
                    m2[a]['tp'] += tp
                    m2[a]['fp'] += fp
                    m2[a]['fn'] += fn
                    m2[a]['steps'] += 1
                    if pred_sids == gold_sids:
                        m2[a]['exact_step'] += 1
                    if not gold_sids:
                        m2[a]['neg_steps'] += 1
                        if pred_sids:
                            m2[a]['neg_fp_steps'] += 1

        # Detailed M2v2 trace inspection (Modules 1-6)
        m2v2 = d_all['M2v2']
        ports = m2v2.get('ports', [])
        hs_ports = [pt for pt in ports if pt['op'] == 'history.search']
        ret_ports = {pt['stage']: pt for pt in ports if pt['op'] == 'evidence.retrieve'}
        ingests = m2v2.get('ingest', [])
        assert len(hs_ports) == len(updates) and len(ingests) == len(updates), (cid, len(hs_ports), len(ingests))

        proposals = m2v2['snapshot']['proposals']
        step_fail_reasons = []

        for step_idx, upd in enumerate(updates):
            inc_sid = f'doc{n_priors + 1 + step_idx}'
            gold_sid = upd['target_sid'] if upd['decision'] != 'none' and upd.get('target_sid') else None
            hs_cands = [c['source_id'] for c in (hs_ports[step_idx]['data'] or {}).get('candidates', [])]
            ing_errs = ingests[step_idx].get('errors') or []
            for err in ing_errs:
                m2['M2v2']['err_' + err.get('message', 'unknown')[:30]] += 1
            unresolved_sids = {e['item_id'] for e in ing_errs if e.get('item_id') and 'Could not bind' in e.get('message', '')}
            step_props = [p for p in proposals if p['candidate']['incoming']['source_id'] == inc_sid]
            bound_sids = {p['candidate']['previous']['source_id'] for p in step_props}
            screened_sids = bound_sids | unresolved_sids

            gold_set = {gold_sid} if gold_sid else set()
            m2['M2v2']['tp'] += len(screened_sids & gold_set)
            m2['M2v2']['fp'] += len(screened_sids - gold_set)
            m2['M2v2']['fn'] += len(gold_set - screened_sids)
            m2['M2v2']['steps'] += 1
            if screened_sids == gold_set:
                m2['M2v2']['exact_step'] += 1
            if not gold_set:
                m2['M2v2']['neg_steps'] += 1
                if screened_sids:
                    m2['M2v2']['neg_fp_steps'] += 1

            # Module 1: history.search Recall@5 on positive updates
            if gold_sid:
                in_hs = gold_sid in hs_cands
                m1['pos_steps'] += 1
                m1[f'{reg}_pos'] += 1
                m1[f'{cat}_step{step_idx + 1}_pos'] += 1
                if in_hs:
                    m1['pos_hit'] += 1
                    m1[f'{reg}_hit'] += 1
                    m1[f'{cat}_step{step_idx + 1}_hit'] += 1
                else:
                    step_fail_reasons.append(('history_search_miss', step_idx))

                # Module 3: Grounding & exact sentence span check when SCREEN caught gold_sid
                if gold_sid in screened_sids:
                    m3['screened_pos'] += 1
                    matching_props = [p for p in step_props if p['candidate']['previous']['source_id'] == gold_sid]
                    if matching_props:
                        m3['bound_pos'] += 1
                        # Check exact target_quote & incoming_quote
                        exact = any(
                            p['candidate']['kind'] == 'correction'
                            and (p['candidate']['previous_assertion'] or p['candidate']['previous'])['quote'] == upd['target_quote']
                            and (p['candidate']['incoming_assertion'] or p['candidate']['incoming'])['quote'] == upd['incoming_quote']
                            for p in matching_props
                        )
                        if any(p['candidate']['kind'] == 'reconsider' for p in matching_props):
                            m3['bound_as_reconsider'] += 1
                        if exact:
                            m3['exact_span'] += 1
                        else:
                            # Check if spans matched even if kind=='reconsider'
                            span_only = any(
                                (p['candidate']['previous_assertion'] or p['candidate']['previous'])['quote'] == upd['target_quote']
                                and (p['candidate']['incoming_assertion'] or p['candidate']['incoming'])['quote'] == upd['incoming_quote']
                                for p in matching_props
                            )
                            if span_only:
                                m3['span_match_reconsider'] += 1
                        if reg == 'multifact' and len(matching_props) > 1:
                            m3['false_sibling_multifact'] += 1
                    else:
                        m3['bind_fail_pos'] += 1
                        step_fail_reasons.append(('select_sent_bind_fail', step_idx))
                elif in_hs:
                    step_fail_reasons.append(('screen_miss', step_idx))

        # Check M1v2 screening for parity (same before read stage)
        m1v2 = d_all['M1v2']
        m1_ingests = m1v2.get('ingest', [])
        for upd_idx, upd in enumerate(updates):
            inc_sid = f'doc{n_priors + 1 + upd_idx}'
            gold_set = {upd['target_sid']} if upd['decision'] != 'none' and upd.get('target_sid') else set()
            ing1_errs = m1_ingests[upd_idx].get('errors') or []
            unres1 = {e['item_id'] for e in ing1_errs if e.get('item_id') and 'Could not bind' in e.get('message', '')}
            bound1 = {p['candidate']['previous']['source_id'] for p in m1v2['snapshot']['proposals'] if p['candidate']['incoming']['source_id'] == inc_sid}
            scr1 = bound1 | unres1
            m2['M1v2']['tp'] += len(scr1 & gold_set)
            m2['M1v2']['fp'] += len(scr1 - gold_set)
            m2['M1v2']['fn'] += len(gold_set - scr1)
            m2['M1v2']['steps'] += 1
            if scr1 == gold_set:
                m2['M1v2']['exact_step'] += 1

        # Module 4: Read-Side Retrieval (current + secondary)
        # Chain sids for each query slot:
        case_seed_miss = False
        for slot in (['current'] + (['secondary'] if row.get('current_secondary') else [])):
            auth_items = row['authorized_secondary'] if slot == 'secondary' else row['authorized_current']
            auth_sids = {it['source_id'] for it in auth_items}
            if slot == 'secondary':
                chain_sids = auth_sids
            elif cat == 'chain_2hop_drift':
                chain_sids = {updates[0]['target_sid'], 'doc19', 'doc20'}
            elif updates[0]['decision'] != 'none' and updates[0].get('target_sid'):
                chain_sids = {updates[0]['target_sid'], f'doc{n_priors + 1}'}
            else:
                chain_sids = auth_sids

            ev_list = ret_ports[slot]['data'] or []
            ret_sids = {e.get('source_id') for e in ev_list if e.get('kind') == 'source'}
            direct_hit = bool(auth_sids & ret_sids)
            seed_hit = bool(chain_sids & ret_sids)
            if not seed_hit:
                case_seed_miss = True
            m4_totals['queries'] += 1
            if direct_hit:
                m4_totals['direct_hit'] += 1
            if seed_hit:
                m4_totals['seed_hit'] += 1
            m4_by_cat[(cat, slot)]['n'] += 1
            if direct_hit:
                m4_by_cat[(cat, slot)]['direct'] += 1
            if seed_hit:
                m4_by_cat[(cat, slot)]['seed'] += 1

        # Module 5: Read-Side Sentence Selector (_select) breakdown on test_v2_eval
        oc = out_by_key[(cid, 'M2v2')]
        for slot in oc['required']:
            ax = oc['axes'].get(slot, {})
            c_ok = ax.get('content', 0)
            k_ok = ax.get('citation', 0)
            m5[f'{slot}_n'] += 1
            m5[f'{slot}_content'] += c_ok
            m5[f'{slot}_citation'] += k_ok
            m5[f'{slot}_both'] += int(bool(c_ok and k_ok))
            if c_ok and not k_ok:
                m5[f'{slot}_overinclude'] += 1
                if cat in ('partial_reject_coexist', 'scale_coexist'):
                    m5['coexist_overinclude'] += 1

        # Module 6: Failure attribution for ALL non-ok M2v2 cases
        if not oc['ok']:
            # Determine unique primary root cause cleanly
            aux_ok = oc.get('aux')
            # Check if primary failed due to write-side error
            if step_fail_reasons:
                reason = step_fail_reasons[0][0]
                fail_attr[reason] += 1
                fail_attr[f'{reason}::{cat}'] += 1
            elif case_seed_miss:
                fail_attr['evidence_retrieve_miss'] += 1
                fail_attr[f'evidence_retrieve_miss::{cat}'] += 1
            else:
                # Write graph intact & seed doc retrieved -> read-side _select error
                overinc = any(
                    oc['axes'].get(s, {}).get('content') == 1 and oc['axes'].get(s, {}).get('citation') == 0
                    for s in oc['required']
                )
                label = 'select_citation_overinclude' if overinc else 'select_wrong_or_missing'
                fail_attr[label] += 1
                fail_attr[f'{label}::{cat}'] += 1

    # Re-verify evidence_retrieve misses inside fail_attr cleanly per case
    print("=== MODULE 1: WRITE-SIDE HISTORY SEARCH (Recall@5 on positive updates) ===")
    print(f"Overall: {m1['pos_hit']}/{m1['pos_steps']} ({100*m1['pos_hit']/m1['pos_steps']:.1f}%)")
    print(f"Regime A (multifact): {m1['multifact_hit']}/{m1['multifact_pos']} ({100*m1['multifact_hit']/m1['multifact_pos']:.1f}%)")
    print(f"Regime B (scale): {m1['scale_hit']}/{m1['scale_pos']} ({100*m1['scale_hit']/m1['scale_pos']:.1f}%)")
    print(f"  chain_2hop_drift Step 1 (doc_t): {m1['chain_2hop_drift_step1_hit']}/{m1['chain_2hop_drift_step1_pos']}")
    print(f"  chain_2hop_drift Step 2 (CHG->doc19): {m1['chain_2hop_drift_step2_hit']}/{m1['chain_2hop_drift_step2_pos']}")

    print("\n=== MODULE 2: DOCUMENT-LEVEL CONFLICT SCREENING (P / R / F1 across arms) ===")
    m2_summary = {}
    for a in arms:
        s = m2[a]
        p = s['tp'] / max(1, s['tp'] + s['fp'])
        r = s['tp'] / max(1, s['tp'] + s['fn'])
        f1 = 2 * p * r / max(1e-9, p + r)
        fpr_neg = s['neg_fp_steps'] / max(1, s['neg_steps']) if 'neg_steps' in s else None
        m2_summary[a] = dict(tp=s['tp'], fp=s['fp'], fn=s['fn'], precision=p, recall=r, f1=f1,
                             exact_steps=s['exact_step'], total_steps=s['steps'], neg_fp=s.get('neg_fp_steps', 0), neg_steps=s.get('neg_steps', 0))
        extra_str = f" | coexist_FP={s['neg_fp_steps']}/{s['neg_steps']}" if s.get('neg_steps') else ""
        print(f"  {a:5s}: P={100*p:5.1f}% R={100*r:5.1f}% F1={100*f1:5.1f}% | ExactSteps={s['exact_step']}/{s['steps']} (TP={s['tp']} FP={s['fp']} FN={s['fn']}){extra_str}")

    print("\n=== MODULE 3: ZERO-EXTRACTION SENTENCE-SPAN GROUNDING (M2v2) ===")
    print(f"Screened True Targets: {m3['screened_pos']}")
    print(f"  Bound Success: {m3['bound_pos']}/{m3['screened_pos']} ({100*m3['bound_pos']/m3['screened_pos']:.1f}%) | Bind Fail (unresolved): {m3['bind_fail_pos']}")
    print(f"  Exact Sentence Span Match (among bound): {m3['exact_span']}/{m3['bound_pos']} ({100*m3['exact_span']/m3['bound_pos']:.1f}%)")
    print(f"  False Sibling Links in multifact: {m3['false_sibling_multifact']}")

    print("\n=== MODULE 4: READ-SIDE PURE HYBRID RETRIEVAL (A2-isolated, M2v2) ===")
    print(f"Overall ({m4_totals['queries']} queries): Direct Authorized Recall@k = {m4_totals['direct_hit']}/{m4_totals['queries']} ({100*m4_totals['direct_hit']/m4_totals['queries']:.1f}%) | Chain-Seed Recall@k = {m4_totals['seed_hit']}/{m4_totals['queries']} ({100*m4_totals['seed_hit']/m4_totals['queries']:.1f}%)")
    for (cat, slot), cnt in sorted(m4_by_cat.items()):
        print(f"  {cat:22s} ({slot:9s}): Direct={cnt['direct']:2d}/{cnt['n']:2d} ({100*cnt['direct']/cnt['n']:5.1f}%) | ChainSeed={cnt['seed']:2d}/{cnt['n']:2d} ({100*cnt['seed']/cnt['n']:5.1f}%)")

    print("\n=== MODULE 5: READ-SIDE EVIDENCE SELECTOR (_select) ===")
    print(f"  current  ({m5['current_n']}): content={m5['current_content']}, citation={m5['current_citation']}, both={m5['current_both']}, over_include(c=1,cit=0)={m5['current_overinclude']}")
    print(f"  secondary({m5['secondary_n']}): content={m5['secondary_content']}, citation={m5['secondary_citation']}, both={m5['secondary_both']}, over_include(c=1,cit=0)={m5['secondary_overinclude']}")
    print(f"  coexist over_include total: {m5['coexist_overinclude']}")
    aux_ok = sum(bool(r['aux']) for r in outcomes if r['arm'] == 'M2v2' and r['review'])
    aux_n = sum(1 for r in outcomes if r['arm'] == 'M2v2' and r['review'])
    print(f"  Oracle-Graph Aux Upper Bound (M2v2): {aux_ok}/{aux_n} ({100*aux_ok/aux_n:.1f}%)")

    print("\n=== MODULE 6: 15 HELD-OUT FAILURE ATTRIBUTION (M2v2) ===")
    top_fails = {k: v for k, v in fail_attr.items() if '::' not in k}
    sub_fails = {k: v for k, v in fail_attr.items() if '::' in k}
    print("By Module Root Cause (sum =", sum(top_fails.values()), "):", top_fails)
    for k, v in sorted(sub_fails.items()):
        print(f"  {k}: {v}")

    print("\n=== MODULE 7 & PER-STAGE TOKEN/CALL PROFILE (n=120 held-out) ===")
    for a in arms:
        parts = []
        tot_tok = sum(v[1] for v in cost[a].values())
        tot_calls = sum(v[0] for v in cost[a].values())
        for grp in ['seed', 'write_stage', 'read_stage']:
            c_n, t_n = cost[a][grp]
            parts.append(f"{grp}={c_n/120:.2f}c/{t_n/120:.0f}t")
        print(f"  {a:5s}: total={tot_calls/120:.2f}calls/{tot_tok/120:.0f}tok | " + " | ".join(parts))

    out_json = dict(
        module1_history_search=dict(m1),
        module2_screen=m2_summary,
        module3_grounding=dict(m3),
        module4_retrieval=dict(
            overall=dict(m4_totals),
            by_cat={f'{c}::{s}': dict(v) for (c, s), v in sorted(m4_by_cat.items())},
        ),
        module5_selector=dict(m5, aux_ok=aux_ok, aux_n=aux_n),
        module6_failure_attribution=dict(fail_attr),
        module7_stage_cost={a: {k: list(v) for k, v in d.items()} for a, d in cost.items()},
    )
    (BASE / 'module_eval_summary.json').write_text(json.dumps(out_json, indent=2))
    print("\nSaved module_eval_summary.json cleanly.")


if __name__ == '__main__':
    main()
