"""Deterministic v2 benchmark generator: Regime A (Mixed Multi-Fact) & Regime B (20-Doc Scale + Multi-Hop)."""
import hashlib
import json
import random
from pathlib import Path

DOMAINS = [
    ("parcel pickup time", "minutes", "standard parcels", "express parcels", 8, 45),
    ("cold storage fee", "dollars", "ambient bays", "chilled bays", 12, 95),
    ("backup retention", "days", "production logs", "staging logs", 14, 180),
    ("batch throughput", "jobs per hour", "priority queue", "overnight queue", 20, 240),
    ("inspection interval", "hours", "weekday shifts", "weekend shifts", 4, 48),
    ("ticket response SLA", "minutes", "tier-one alerts", "tier-two alerts", 5, 60),
    ("archive quota", "gigabytes", "research teams", "guest accounts", 50, 500),
    ("session timeout", "minutes", "internal portals", "partner portals", 10, 120),
    ("calibration window", "days", "optical sensors", "thermal sensors", 7, 90),
    ("dock loading cap", "pallets", "northbound vans", "local vans", 6, 40),
    ("staging buffer", "megabytes", "edge nodes", "core nodes", 64, 1024),
    ("audit sample rate", "percent", "automated runs", "manual reviews", 5, 50),
]

SIBLING_METRICS = [
    ("badge deposit", "dollars", 10, 60),
    ("locker count", "units", 8, 80),
    ("curfew hour", "PM", 6, 11),
    ("escort limit", "visitors", 2, 12),
    ("gate width", "meters", 3, 18),
    ("pallet weight", "kilograms", 100, 900),
]

DEV_FIRST = [
    "Alder", "Bramble", "Cedar", "Dover", "Elm", "Falcon", "Granite", "Harbor", "Iron", "Juniper",
    "Kestrel", "Linden", "Maple", "Nectar", "Opal", "Pine", "Quartz", "Redwood", "Slate", "Thistle",
    "Umber", "Vale", "Willow", "Yarrow", "Zephyr", "Amber", "Birch", "Cairn", "Drift", "Ever",
]
DEV_SECOND = ["Depot", "Center", "Works", "Station", "Hub", "Terminal", "Annex", "Vault"]

TEST_FIRST = [
    "Acorn", "Basalt", "Clover", "Delta", "Flint", "Gale", "Hazel", "Ivory", "Jade", "Kelp",
    "Larch", "Moss", "Nimbus", "Onyx", "Pebble", "Quill", "Rowan", "Spruce", "Tamar", "Verve",
    "Wren", "Zinnia", "Briar", "Cobalt", "Dune", "Fjord", "Grove", "Heath", "Inlet", "Loom",
]
TEST_SECOND = ["Facility", "Complex", "Exchange", "Yard", "Office", "Grid", "Outpost", "Foundry"]

LEGACY_WINGS = [
    ("Heritage Wing", "Project Meridian", "MER-104"),
    ("Founders Hall", "Phase Solstice", "SOL-209"),
    ("West Rotunda", "Program Halcyon", "HAL-317"),
    ("Civic Atrium", "Campaign Borealis", "BOR-412"),
    ("Canal Annex", "Survey Vesper", "VES-528"),
    ("Signal Tower", "Docket Polaris", "POL-631"),
]


def _pick_values(rng, lo, hi, unit, count=4):
    vals = rng.sample(range(lo, hi + 1), count)
    return [f"{v} {unit}" for v in vals]


def _make_entities(firsts, seconds, n, rng):
    pool = [f"{a} {b}" for a in firsts for b in seconds]
    rng.shuffle(pool)
    return pool[:n]


def _distractor_doc(rng, entity, dom, sib):
    metric, unit, sc1, sc2, lo, hi = dom
    s_metric, s_unit, slo, shi = sib
    v1, v2 = _pick_values(rng, lo, hi, unit, 2)
    sv = f"{rng.randint(slo, shi)} {s_unit}"
    return (
        f"For {entity}, the {metric} under {sc1} is {v1}. "
        f"At {entity}, the {s_metric} is set to {sv}. "
        f"In {entity} records, {metric} for {sc2} is {v2}."
    )


def build_multifact_case(idx, subtype, entity, distractors, rng):
    dom = DOMAINS[idx % len(DOMAINS)]
    sib1 = SIBLING_METRICS[idx % len(SIBLING_METRICS)]
    sib2 = SIBLING_METRICS[(idx + 2) % len(SIBLING_METRICS)]
    metric, unit, sc1, sc2, lo, hi = dom
    v_old, v_new, v_co = _pick_values(rng, lo, hi, unit, 3)
    s1_name, s1_unit, s1_lo, s1_hi = sib1
    s2_name, s2_unit, s2_lo, s2_hi = sib2
    sv1 = f"{rng.randint(s1_lo, s1_hi)} {s1_unit}"
    sv2 = f"{rng.randint(s2_lo, s2_hi)} {s2_unit}"

    # Multi-fact target document (3 independent factual sentences in one doc).
    f_target = f"At {entity}, the {metric} for {sc1} is {v_old}."
    f_sib1 = f"At {entity}, the {s1_name} is {sv1}."
    f_sib2 = f"At {entity}, the {s2_name} is {sv2}."
    target_doc = f"{f_target} {f_sib1} {f_sib2}"

    t_pos = rng.randrange(5)
    priors = [_distractor_doc(rng, distractors[i], DOMAINS[(idx + i + 1) % len(DOMAINS)],
                              SIBLING_METRICS[(idx + i + 1) % len(SIBLING_METRICS)])
              for i in range(4)]
    priors.insert(t_pos, target_doc)
    t_sid = f"doc{t_pos + 1}"
    new_sid = "doc6"

    if subtype == "partial_adopt_sibling":
        f_upd = f"Correction: at {entity}, the {metric} for {sc1} is revised from {v_old} to {v_new}."
        upd_text = f"{f_upd} Routine inspection notes remain logged at {entity}."
        updates = [dict(text=upd_text, target_sid=t_sid, decision="adopt", target_quote=f_target, incoming_quote=f_upd)]
        q1 = f"At {entity}, what {s1_name} does the team currently require? Is any change pending?"
        auth1 = [dict(source_id=t_sid, text=f_sib1)]
        q2 = None
        auth2 = None
    elif subtype == "partial_reject_coexist":
        f_chall = f"A draft memo claims the {metric} for {sc1} at {entity} should be {v_new} instead of {v_old}."
        f_coex = f"Separately, at {entity}, the {metric} for {sc2} is {v_co}."
        upd_text = f"{f_chall} {f_coex}"
        updates = [dict(text=upd_text, target_sid=t_sid, decision="retain", target_quote=f_target, incoming_quote=f_chall)]
        q1 = f"At {entity}, what {metric} applies to {sc1}? Is any revision pending?"
        auth1 = [dict(source_id=t_sid, text=f_target)]
        q2 = f"At {entity}, what {metric} applies to {sc2}?"
        auth2 = [dict(source_id=new_sid, text=f_coex)]
    elif subtype == "partial_adopt_target":
        f_upd = f"Correction: at {entity}, the {metric} for {sc1} is updated from {v_old} to {v_new}."
        upd_text = f"{f_upd} Facility hours at {entity} stay unchanged."
        updates = [dict(text=upd_text, target_sid=t_sid, decision="adopt", target_quote=f_target, incoming_quote=f_upd)]
        q1 = f"At {entity}, what {metric} is currently in force for {sc1}?"
        auth1 = [dict(source_id=new_sid, text=f_upd)]
        q2 = f"At {entity}, what {s1_name} currently applies?"
        auth2 = [dict(source_id=t_sid, text=f_sib1)]
    elif subtype == "partial_retain_target":
        f_chall = f"An unverified field note proposes changing the {metric} for {sc1} at {entity} from {v_old} to {v_new}."
        upd_text = f"{f_chall} General safety guidelines at {entity} were reviewed."
        updates = [dict(text=upd_text, target_sid=t_sid, decision="retain", target_quote=f_target, incoming_quote=f_chall)]
        q1 = f"At {entity}, what {metric} is currently recognized for {sc1}? Is any change unresolved?"
        auth1 = [dict(source_id=t_sid, text=f_target)]
        q2 = None
        auth2 = None
    else:
        raise ValueError(subtype)

    raw_id = hashlib.sha256(f"multifact|{subtype}|{entity}|{idx}".encode()).hexdigest()[:16]
    row = dict(
        id=raw_id,
        regime="multifact",
        category=subtype,
        entity=entity,
        priors=priors,
        updates=updates,
        current=q1,
        authorized_current=auth1,
    )
    if q2:
        row["current_secondary"] = q2
        row["authorized_secondary"] = auth2
    return row


def build_scale_case(idx, subtype, entity, distractors, rng):
    dom = DOMAINS[idx % len(DOMAINS)]
    sib = SIBLING_METRICS[idx % len(SIBLING_METRICS)]
    wing, proj, ref_code = LEGACY_WINGS[idx % len(LEGACY_WINGS)]
    metric, unit, sc1, sc2, lo, hi = dom
    v0, v1, v2, v_co = _pick_values(rng, lo, hi, unit, 4)

    # Rich legacy context in initial doc_t; distractors share domain/metric to challenge top-k.
    f_init = (
        f"During {proj} ({ref_code}) at the {wing}, {entity} recorded a {metric} "
        f"of {v0} for {sc1}."
    )
    s_metric, s_unit, slo, shi = sib
    sv = f"{rng.randint(slo, shi)} {s_unit}"
    target_doc = f"{f_init} Standard {s_metric} at {entity} is {sv}."

    priors = []
    for i in range(17):
        d_ent = distractors[i]
        # Half share the exact same domain/metric; half use nearby domains; 3 mention wing/proj distractors.
        d_dom = dom if i < 9 else DOMAINS[(idx + i) % len(DOMAINS)]
        d_sib = SIBLING_METRICS[(idx + i + 1) % len(SIBLING_METRICS)]
        txt = _distractor_doc(rng, d_ent, d_dom, d_sib)
        if i < 7:
            txt = f"Under {proj} ({ref_code}) at the {wing}, archival notes cover {d_ent}. " + txt
        priors.append(txt)

    t_pos = rng.randrange(18)
    priors.insert(t_pos, target_doc)
    t_sid = f"doc{t_pos + 1}"

    if subtype == "chain_2hop_drift":
        chg = f"CHG-{100 + idx}"
        u1_sent = f"Change ticket {chg}: for {entity}, the {metric} under {sc1} is revised from {v0} to {v1}."
        u2_sent = f"Addendum to {chg}: the approved figure of {v1} is further adjusted to {v2}."
        updates = [
            dict(text=f"{u1_sent} Filing logged by operations.", target_sid=t_sid, decision="adopt", target_quote=f_init, incoming_quote=u1_sent),
            dict(text=f"{u2_sent} Effective immediately.", target_sid="doc19", decision="adopt", target_quote=u1_sent, incoming_quote=u2_sent),
        ]
        q1 = (
            f"Under {proj} ({ref_code}) at the {wing}, what is the current {metric} "
            f"for {entity} ({sc1}), originally recorded at {v0}?"
        )
        auth1 = [dict(source_id="doc20", text=u2_sent)]
        q2 = None
        auth2 = None
    elif subtype == "scale_adopt_drift":
        u1_sent = f"Operational addendum: the {entity} {metric} ({sc1}) is revised from {v0} to {v1}."
        updates = [dict(text=f"{u1_sent} Filing logged by operations.", target_sid=t_sid, decision="adopt", target_quote=f_init, incoming_quote=u1_sent)]
        q1 = (
            f"Under {proj} ({ref_code}) at the {wing}, what is the current {metric} "
            f"for {entity} ({sc1}), originally recorded at {v0}?"
        )
        auth1 = [dict(source_id="doc19", text=u1_sent)]
        q2 = None
        auth2 = None
    elif subtype == "scale_retain":
        u1_sent = f"An unconfirmed field report proposes changing the {entity} {metric} for {sc1} from {v0} to {v1}."
        updates = [dict(text=f"{u1_sent} Pending sign-off.", target_sid=t_sid, decision="retain", target_quote=f_init, incoming_quote=u1_sent)]
        q1 = (
            f"Under {proj} ({ref_code}) at the {wing}, what {metric} applies to {entity} ({sc1})? "
            f"Is any change pending?"
        )
        auth1 = [dict(source_id=t_sid, text=f_init)]
        q2 = None
        auth2 = None
    elif subtype == "scale_coexist":
        u1_sent = f"For {entity}, the {metric} under {sc2} is set to {v_co}."
        updates = [dict(text=f"{u1_sent} Separate scope recorded.", target_sid=None, decision="none")]
        q1 = f"Under {proj} ({ref_code}) at the {wing}, what {metric} applies to {entity} for {sc1}?"
        auth1 = [dict(source_id=t_sid, text=f_init)]
        q2 = f"For {entity}, what {metric} applies under {sc2}?"
        auth2 = [dict(source_id="doc19", text=u1_sent)]
    else:
        raise ValueError(subtype)

    raw_id = hashlib.sha256(f"scale|{subtype}|{entity}|{idx}".encode()).hexdigest()[:16]
    row = dict(
        id=raw_id,
        regime="scale",
        category=subtype,
        entity=entity,
        priors=priors,
        updates=updates,
        current=q1,
        authorized_current=auth1,
    )
    if q2:
        row["current_secondary"] = q2
        row["authorized_secondary"] = auth2
    return row


def generate_split(firsts, seconds, rng):
    # 120 unique primary entities (60 multifact + 60 scale) + distractors drawn from remaining pool.
    all_ents = _make_entities(firsts, seconds, len(firsts) * len(seconds), rng)
    primary_ents = all_ents[:120]
    distractor_pool = all_ents[120:]

    mf_types = ["partial_adopt_sibling", "partial_reject_coexist", "partial_adopt_target", "partial_retain_target"]
    sc_types = ["chain_2hop_drift", "scale_adopt_drift", "scale_retain", "scale_coexist"]
    rows = []
    for i in range(60):
        ent = primary_ents[i]
        dists = rng.sample(distractor_pool, 4)
        rows.append(build_multifact_case(i, mf_types[i % 4], ent, dists, rng))
    for i in range(60):
        ent = primary_ents[60 + i]
        dists = rng.sample(distractor_pool, 17)
        rows.append(build_scale_case(i, sc_types[i % 4], ent, dists, rng))

    # Validate span integrity before writing.
    for r in rows:
        docs = {f"doc{k}": t for k, t in enumerate(r["priors"] + [u["text"] for u in r["updates"]], 1)}
        for auth in r["authorized_current"] + r.get("authorized_secondary", []):
            assert auth["text"] in docs[auth["source_id"]], (r["id"], auth)
    return rows


def main():
    rng = random.Random(20261209)
    dev_rows = generate_split(DEV_FIRST, DEV_SECOND, rng)
    test_rows = generate_split(TEST_FIRST, TEST_SECOND, rng)

    assert len({r["id"] for r in dev_rows}) == 120
    assert len({r["id"] for r in test_rows}) == 120
    assert not ({r["entity"] for r in dev_rows} & {r["entity"] for r in test_rows})
    assert not ({r["id"] for r in dev_rows} & {r["id"] for r in test_rows})

    out = Path(__file__).resolve().parent
    (out / "dev_v2.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dev_rows))
    (out / "test_v2.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in test_rows))
    hashes = "".join(
        hashlib.sha256((out / name).read_bytes()).hexdigest() + "  " + name + "\n"
        for name in ("dev_v2.jsonl", "test_v2.jsonl", "data_v2.py")
    )
    (out / "data_v2.sha256").write_text(hashes)
    print("Generated dev_v2:", len(dev_rows), "test_v2:", len(test_rows), "disjoint entities verified.")


if __name__ == "__main__":
    main()
