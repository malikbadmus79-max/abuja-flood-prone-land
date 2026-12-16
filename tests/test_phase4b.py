"""Phase 4b tests (post-hoc layer validation): helpers on synthetic inputs, the hand-coded event classes against the
event log text, and consistency of the outputs."""
import numpy as np
import pandas as pd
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
    for rid, (c, text, basis, mixed, note) in vl.CLASSES.items():
        assert c in (vl.RIVER, vl.URBAN, vl.NOT_STATED) and basis in bases and isinstance(mixed, bool)
        assert (c == vl.NOT_STATED) == (basis == "not stated") == (text == ""), rid
        if not text:
            continue
        src = " | ".join(vl.text_sources(ev, rid, basis)).lower()
        for seg in text.split(";"):  # each part verbatim, after an attribution such as "engineer quoted: "
            seg = seg.strip().lower().split(": ", 1)[-1]
            assert seg in src, (rid, seg)


def test_event_classes_output():
    c = pd.read_csv(V / "event_classes.csv")
    assert len(c) == len(vl.CLASSES) and c.row_id.is_unique
    assert c.set_index("row_id")["class"].to_dict() == {k: v[0] for k, v in vl.CLASSES.items()}


# ---------------------------------------------------------------- outputs
def test_layers_summary_is_consistent():
    s = pd.read_csv(V / "layers_summary.csv")
    assert len(s) == len(vl.LAYERS) * 3 * len(vl.BUFFERS_4B) * 2
    assert np.allclose(s.hit_rate, s.hits / s.n) and np.allclose(s.lift, s.hit_rate / s.settled_share)
    assert np.allclose(s.max_possible_lift, 1 / s.settled_share)
    assert (s.lift_lo <= s.lift + 1e-9).all() and (s.lift <= s.lift_hi + 1e-9).all()
    # wider cut-off -> more settled land flagged, per layer and buffer
    for (lay, b, u), d in s.groupby(["layer", "buffer_m", "unit"]):
        d = d.set_index("variant").settled_share
        assert d["low"] <= d["central"] <= d["high"], (lay, b, u)
    # the Phase 4 headline is reproduced exactly
    h = s[(s.layer == "flood v2 (Phase 4)") & (s.variant == "central") & (s.buffer_m == 250) & (s.unit == "all rows")].iloc[0]
    assert (h.n, h.hits) == (30, 19)


def test_auc_class_power_and_verdict_tables():
    a = pd.read_csv(V / "layers_auc.csv")
    assert a.auc.between(0, 1).all() and (a.auc_lo <= a.auc_hi).all() and set(a.baseline) == {"ghs", "area"}
    s = pd.read_csv(V / "layers_summary.csv")
    c = pd.read_csv(V / "class_hit_rates.csv")
    for (lay, b), d in c.groupby(["layer", "buffer_m"]):
        parts, al = d[d["class"] != "all"], d[d["class"] == "all"].iloc[0]
        assert parts.n.sum() == al.n and parts.hits.sum() == al.hits
        ref = s[(s.layer == lay) & (s.variant == "central") & (s.buffer_m == b) & (s.unit == "all rows")].iloc[0]
        assert (al.n, al.hits) == (ref.n, ref.hits)
    p = pd.read_csv(V / "power.csv")
    assert len(p) == (s.unit == "all rows").sum()
    assert (p.min_detectable_lift.dropna() <= p.max_possible_lift[p.min_detectable_lift.notna()] + 1e-9).all()
    v = pd.read_csv(V / "layers_fluvial_verdict.csv").set_index("check").passed
    assert v["PASS (all three)"] == v.drop("PASS (all three)").all()
