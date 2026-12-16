"""Phase 4b tests (post-hoc layer validation): helpers on synthetic inputs, the hand-coded event classes against the
event log text, and consistency of the outputs."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import binom

from src import s40_validation_layers as vl
from src.config import PROCESSED

V = PROCESSED / "validation"


# ---------------------------------------------------------------- helpers
def test_min_detectable_lift_matches_exact_binomial():
    n, share = 30, 0.2
    lift, k = vl.min_detectable_lift(n, share)
    # k is the smallest critical count at level alpha
    assert binom.sf(k - 1, n, share) <= vl.ALPHA_ONE_SIDED < binom.sf(k - 2, n, share)
    # at the returned lift the test has the stated power
    assert np.isclose(binom.sf(k - 1, n, lift * share), vl.POWER, atol=1e-6)
    # a layer flagging (almost) everything cannot detect any lift
    assert np.isnan(vl.min_detectable_lift(30, 0.95)[0])
    # more places -> smaller detectable lift
    assert vl.min_detectable_lift(300, share)[0] < lift


def test_layer_zone_uses_half_cell_rule():
    from src.grid import G30, G100
    z = np.zeros((G30.height, G30.width), dtype="float32")
    zone, share = vl.layer_zone(z)
    assert zone.shape == (G100.height, G100.width) and not zone.any() and np.nanmax(share) == 0
    zone, share = vl.layer_zone(np.ones_like(z))
    assert zone[G100.height // 2, G100.width // 2]


# ---------------------------------------------------------------- event classes
def test_every_event_row_is_classified_from_its_cited_text():
    ev = pd.read_csv(PROCESSED / "flood_events.csv")
    assert set(ev.row_id) == set(vl.CLASSES)
    bases = {"own cause", "own quote or place", "same place", "same event", "not stated"}
    for rid, (c, text, basis, rule, note) in vl.CLASSES.items():
        assert c in vl.CLASS_ORDER and basis in bases and rule in ("C0", "C1", "C2", "C3", "C4", "C5"), rid
        assert (rule == "C0") == (basis == "not stated") == (text == ""), rid
        assert (rule in ("C0", "C3")) == (c == vl.NOT_STATED), rid  # rain alone is not a type
        if rule == "C2":
            assert c == vl.MIXED, rid
        if not text:
            continue
        src = " | ".join(vl.text_sources(ev, rid, basis)).lower()
        for seg in text.split(";"):  # each part verbatim, after an attribution such as "engineer quoted: "
            seg = seg.strip().lower().split(": ", 1)[-1]
            assert seg in src, (rid, seg)


def test_crossing_rule_is_consistent():
    """C4: a row is coded by the crossing rule exactly when its own place names a bridge, culvert or river crossing
    (not a road underpass), or its own quote / cause puts the flood at a culvert. It is then river/valley, or mixed if
    its own cause names drainage."""
    ev = pd.read_csv(PROCESSED / "flood_events.csv")
    for _, r in ev.iterrows():
        c, text, basis, rule, note = vl.CLASSES[int(r.row_id)]
        place = str(r.place_as_reported).lower()
        own = f"{r.quote} | {r.reported_cause}".lower()
        crossing = (any(w in place for w in ("bridge", "culvert", "river crossing")) and "under bridge" not in place) \
            or "culvert" in own
        assert (rule == "C4") == crossing, (r.row_id, rule)
        if rule == "C4":
            assert c == (vl.MIXED if "drain" in str(r.reported_cause).lower() else vl.RIVER), r.row_id


def test_event_classes_output():
    c = pd.read_csv(V / "event_classes.csv")
    ev = pd.read_csv(PROCESSED / "flood_events.csv")
    assert len(c) == (ev.status == "kept").sum() and c.row_id.is_unique
    assert c.set_index("row_id")["class"].to_dict() == {k: vl.CLASSES[k][0] for k in c.row_id}
    assert set(c.columns) >= {"class", "rule", "deciding_text", "basis", "note"}


# ---------------------------------------------------------------- outputs
def test_layers_summary_is_consistent():
    s = pd.read_csv(V / "layers_summary.csv")
    assert len(s) == len(vl.LAYERS) * 3 * len(vl.BUFFERS_4B) * len(vl.UNITS)
    assert np.allclose(s.lift, s.hit_rate / s.settled_share)
    assert np.allclose(s.max_possible_lift, 1 / s.settled_share)
    assert (s.lift_lo <= s.lift + 1e-9).all() and (s.lift <= s.lift_hi + 1e-9).all()
    r = s[s.unit != "events"]
    assert np.allclose(r.hit_rate, r.hits / r.n)
    # wider cut-off -> more settled land flagged, per layer and radius
    for (lay, b, u), d in s.groupby(["layer", "buffer_m", "unit"]):
        d = d.set_index("variant").settled_share
        assert d["low"] <= d["central"] <= d["high"], (lay, b, u)
    # the Phase 4 headline (flood v2 central, main radius, events) is reproduced exactly
    h = s[(s.layer == "flood v2 (Phase 4)") & (s.variant == "central") & (s.buffer_m.astype(str) == "main") & (s.unit == "events")].iloc[0]
    q = pd.read_csv(V / "validation_summary.csv")
    q = q[(q.flood_variant == "central") & (q.buffer_m.astype(str) == "main") & (q.unit == "events") & (q.tuning_places == "without tuning")].iloc[0]
    assert (h.n, h.lift) == (q.n, pytest.approx(q.lift))


def test_auc_class_power_and_verdict_tables():
    a = pd.read_csv(V / "layers_auc.csv")
    assert a.auc.between(0, 1).all() and (a.auc_lo <= a.auc_hi).all() and set(a.baseline) == {"ghs", "area"}
    s = pd.read_csv(V / "layers_summary.csv")
    c = pd.read_csv(V / "class_hit_rates.csv")
    for (lay, b), d in c.groupby(["layer", "buffer_m"]):
        parts, al = d[d["class"] != "all"], d[d["class"] == "all"].iloc[0]
        assert parts.n_rows.sum() == al.n_rows and parts.hits.sum() == al.hits
        ref = s[(s.layer == lay) & (s.variant == "central") & (s.buffer_m.astype(str) == str(b)) & (s.unit == "all rows")].iloc[0]
        assert (al.n_rows, al.hits) == (ref.n, ref.hits)
    p = pd.read_csv(V / "power.csv")
    e = s[s.unit == "events"]
    assert len(p) == len(e) and (p.n_events == e.n.to_numpy()).all()  # power with n = number of events
    assert (p.min_detectable_lift.dropna() <= p.max_possible_lift[p.min_detectable_lift.notna()] + 1e-9).all()
    v = pd.read_csv(V / "layers_fluvial_verdict.csv")
    for _, g in v.groupby("unit"):
        g = g.set_index("check").passed
        assert g["PASS (all three)"] == g.drop("PASS (all three)").all()
