import pytest

from udisplit import config, geometry, paper, sky


@pytest.fixture(scope="module")
def cfg():
    return config.load()


def test_grid_is_800_points_and_2190_hours(cfg):
    s = geometry.sensors(cfg)
    assert s.n_grid == 800 and (s.nx, s.ny) == (20, 40)
    assert sky.analysis_mask(cfg).sum() == 2190


def test_ceiling_cells_cover_ceiling_minus_openings(cfg):
    room = cfg["room"]
    cells = geometry._ceiling_cells(room)
    area = sum((xb - xa) * (yb - ya) for xa, xb, ya, yb in cells)
    assert area == pytest.approx(room["width"] * room["length"] * (1 - geometry.skylight_area_ratio(room)))


def test_scene_has_three_skylights(cfg):
    txt = geometry.scene(cfg, 0.78, direct=False)
    assert txt.count("glazing polygon skylight_") == 3
    assert "void plastic floor_mat\n0\n0\n5 0.0000" in geometry.scene(cfg, 0.78, direct=True)


def test_overlapping_skylights_rejected(cfg):
    room = dict(cfg["room"], skylights=[{"cx": 5, "cy": 5, "w": 2, "l": 2}, {"cx": 5.5, "cy": 5.5, "w": 2, "l": 2}])
    with pytest.raises(ValueError):
        geometry._openings(room)


def test_four_climates_with_sources(cfg):
    # The paper's four climates; the reference is one of them; every weather file has a download source.
    assert config.climate_ids(cfg) == ["SIN", "PHX", "SFO", "OSL"]
    assert config.reference_climate(cfg) in config.climate_ids(cfg)
    for c in config.climates(cfg):
        assert c["file"].endswith(".epw") and c["url"].startswith("https://"), c["id"]
    assert config.weather_path(cfg, "SFO").exists()     # the one file shipped with the repository


def test_glass_steps_include_fine_sweep(cfg):
    steps = config.glass_steps(cfg)
    assert {0.75, 0.7625, 0.775, 0.7875, 0.80, 0.8125, 0.78, 0.40} == set(steps)


def test_template_render_and_unknown_key():
    nums = {"a": 0.484, "probes": {"A": {"within": 0.26}}, "n": 800}
    out = paper.render("{{a|pct1}} {{probes.A.within|pct}} {{n|int}}", nums, latex=False)
    assert out == "48.4% 26% 800"
    with pytest.raises(KeyError):
        paper.render("{{missing}}", nums)


def test_template_render_escapes_latex():
    # 0.484 -> "48.4%" -> "48.4\%"; 1e-5 with |g -> "1e-05"; the EPW name's underscores are escaped
    nums = {"a": 0.484, "lw": 1.0e-5, "epw": "USA_CA_SFO.epw", "n": 2190}
    out = paper.render(r"{{a|pct1}} {{lw|g}} \texttt{{{epw}}} {{n|int}}", nums)
    assert out == r"48.4\% 1e-05 \texttt{USA\_CA\_SFO.epw} 2,190"


def test_template_word_format():
    # counts up to ten are spelled out in running text; 8.0 -> "eight", 10 -> "ten", 11 -> "11", 2190 -> "2,190"
    nums = {"a": 8.0, "b": 10, "c": 11, "d": 2190, "e": 0, "lat": 37.62}
    assert paper.render("{{lat|f1}}", nums) == "37.6"
    assert paper.render("{{a|word}} {{b|word}} {{c|word}} {{d|word}} {{e|word}}", nums) == "eight ten 11 2,190 zero"
