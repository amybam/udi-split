"""Radiance engine checks (make test-all)."""
import numpy as np
import pytest

from udisplit import config, metrics, radiance, simulate, sky

pytestmark = pytest.mark.radiance


@pytest.fixture(scope="module")
def cfg(tmp_path_factory):
    if not radiance.available():
        pytest.skip("Radiance not available")
    c = config.load(smoke=True)
    c["study"]["runs_dir"] = str(tmp_path_factory.mktemp("runs"))
    c["radiance"]["total"] = {"ab": 4, "ad": 2048, "lw": 5e-5}   # enough to make floor totals stable
    return c


def test_glass_linearity_and_spatial_sense(cfg):
    cid = config.reference_climate(cfg)
    sk = sky.build(cfg, cid)
    for T in (0.40, 0.80):
        simulate.simulate(cfg, T, cid, sk, nproc=2)
    E40, _, sens = simulate.load(cfg, 0.40, cid)
    E80, _, _ = simulate.load(cfg, 0.80, cid)
    m = sky.analysis_mask(cfg)
    ratio = E80[m][:, sens.grid].sum() / E40[m][:, sens.grid].sum()
    # Doubling normal-incidence T a little more than doubles floor light: Radiance glass loses more at
    # oblique incidence when T is low. Single probes are too noisy at test quality; use the floor total.
    assert 1.9 < ratio < 3.0
    A, C = sens.probe_names.index("A"), sens.probe_names.index("C")
    tot = E80[m][:, sens.probes].sum(0)
    assert tot[A] > 3 * tot[C]                       # under a skylight >> corner
    bwa = metrics.split(E80[:, sens.grid], m, (200, 600))
    assert np.allclose(bwa.sum(1), 1)


def test_coefficients_shared_across_climates(cfg):
    # One ray-trace per glass step; each climate only adds its own sky and sun pass. Oslo (60 N) gets less
    # light on the floor over the analysis hours than Phoenix (33 N) from the same coefficients.
    T = 0.80
    for cid in ("PHX", "OSL"):
        simulate.simulate(cfg, T, cid, nproc=2)
    assert simulate.coeff_path(cfg, T).exists()
    m = sky.analysis_mask(cfg)
    ephx, _, sens = simulate.load(cfg, T, "PHX")
    eosl, _, _ = simulate.load(cfg, T, "OSL")
    assert eosl[m][:, sens.grid].sum() < ephx[m][:, sens.grid].sum()
