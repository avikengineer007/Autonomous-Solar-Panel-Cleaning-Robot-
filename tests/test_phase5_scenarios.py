from sim.panel_sim import PanelSimulator, SimConfig
from control.adaptive_controller import run_cleaning_mission


def test_flat_0deg_panel_run():
    """Phase 5a (Simulated): Flat 0-deg run with edges."""
    sim = PanelSimulator(SimConfig(tilt_deg=0.0, seed=101))
    sim.populate_dirt(dust_patches=4, mud_patches=1)
    m = run_cleaning_mission(sim, adaptive=True)
    assert sim.edge_crossings == 0
    assert m.coverage_pct >= 95.0
    assert m.dirt_removal_pct >= 85.0
    assert m.returned_to_dock is True


def test_tilted_10deg_and_20deg_tethered_run():
    """Phase 5b (Simulated): 10-deg and 20-deg tilted runs with stubborn spots & cracks."""
    for tilt in (10.0, 20.0):
        sim = PanelSimulator(SimConfig(tilt_deg=tilt, seed=202))
        sim.populate_dirt(dust_patches=4, mud_patches=2, bird_droppings=1, cracks=1)
        m = run_cleaning_mission(sim, adaptive=True)
        assert sim.edge_crossings == 0
        assert m.coverage_pct >= 95.0
        assert m.returned_to_dock is True
        assert len(m.flagged_cells) >= 1
