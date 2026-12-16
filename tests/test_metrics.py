import numpy as np
import pytest

from udisplit import metrics


def test_split_inclusive_edges():
    # 4 hours at one point: 199 (below), 200 (within), 600 (within), 601 (above)
    E = np.array([[199.0], [200.0], [600.0], [601.0]])
    bwa = metrics.split(E, np.ones(4, bool), (200, 600))
    assert bwa.tolist() == [[0.25, 0.5, 0.25]]


def test_split_respects_mask_and_sums_to_one():
    rng = np.random.default_rng(0)
    E = rng.uniform(0, 2000, size=(48, 30))
    mask = (np.arange(48) % 24 >= 10) & (np.arange(48) % 24 < 16)
    bwa = metrics.split(E, mask, (200, 600))
    assert np.allclose(bwa.sum(1), 1)
    E2 = E.copy(); E2[~mask] = 1e6          # changes outside the mask must not matter
    assert np.allclose(metrics.split(E2, mask, (200, 600)), bwa)


def test_udi_is_within_share():
    bwa = np.array([[0.2, 0.5, 0.3]])
    assert metrics.udi(bwa)[0] == 0.5


def test_balance():
    bwa = np.array([[0.8, 0.2, 0.0], [0.0, 0.2, 0.8], [0.3, 0.4, 0.3], [0.0, 1.0, 0.0]])
    b = metrics.balance(bwa)
    assert b[0] == -1 and b[1] == 1 and b[2] == 0 and np.isnan(b[3])


def test_ambiguity_hand_case():
    # Three points with equal UDI 0.2: one all-dark failure, one all-bright, one split.
    # Pairs (dark, bright): |dbal| = 2 -> opposite; (dark, split): 1 -> opposite (gap >= 1.0);
    # (bright, split): 1 -> opposite. All 3 pairs UDI-equal -> rate 3/3.
    bwa = np.array([[0.8, 0.2, 0.0], [0.0, 0.2, 0.8], [0.4, 0.2, 0.4]])
    a = metrics.ambiguity(bwa, udi_tol=0.05, balance_gap=1.0)
    assert a["udi_equal_pairs"] == 3 and a["opposite_pairs"] == 3
    a2 = metrics.ambiguity(bwa, udi_tol=0.05, balance_gap=1.5)
    assert a2["opposite_pairs"] == 1


def test_dominant_and_share_fine():
    bwa = np.array([[0.6, 0.3, 0.1], [0.1, 0.8, 0.1], [0.4, 0.3, 0.3]])
    assert metrics.dominant(bwa).tolist() == ["below", "within", "mixed"]
    assert metrics.share_fine(bwa) == pytest.approx(1 / 3)


def test_area_temporal_is_dual():
    E = np.array([[100.0, 300.0, 900.0, 900.0]])   # one hour, four points
    at = metrics.area_temporal(E, (200, 600))
    assert at.tolist() == [[0.25, 0.25, 0.5]]


def test_ternary_rgb_corners_and_mid():
    corners = np.eye(3)
    rgb = metrics.ternary_rgb(corners)
    assert rgb.tolist() == [[0, 1, 1], [1, 1, 1], [1, 0, 0]]
    mid = metrics.ternary_rgb(np.array([[0.5, 0.0, 0.5]]))
    assert np.allclose(mid, 0.5)                      # split failure reads as mid-grey in sRGB blend
    ok = metrics.ternary_rgb(corners, space="oklab")
    assert np.allclose(ok, rgb, atol=2e-3)            # oklab blend keeps the corner colours


def test_ternary_xy_corners():
    xy = metrics.ternary_xy(np.eye(3))
    assert np.allclose(xy, [[0, 0], [0.5, np.sqrt(3) / 2], [1, 0]])
