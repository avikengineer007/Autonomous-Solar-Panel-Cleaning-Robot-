from sim.panel_sim import PanelSimulator, SimConfig
from control.adaptive_controller import run_cleaning_mission


def test_adaptive_cleaning_acceptance_targets():
    """
    Acceptance targets:
    - >= 95% coverage
    - >= 85% dirt removal for loose dust
    - Less water and energy than fixed-intensity run on same soiling
    - No edge crossings
    """
    cfg = SimConfig(seed=42, tilt_deg=10.0)

    # Adaptive run
    sim_adapt = PanelSimulator(cfg)
    sim_adapt.populate_dirt(dust_patches=5, mud_patches=2)
    m_adapt = run_cleaning_mission(sim_adapt, adaptive=True)

    # Fixed-intensity run on identical soiling
    sim_fixed = PanelSimulator(cfg)
    sim_fixed.populate_dirt(dust_patches=5, mud_patches=2)
    m_fixed = run_cleaning_mission(sim_fixed, adaptive=False)

    assert sim_adapt.edge_crossings == 0
    assert m_adapt.coverage_pct >= 95.0
    assert m_adapt.dirt_removal_pct >= 85.0
    assert m_adapt.returned_to_dock is True
    assert m_adapt.water_used_ml < m_fixed.water_used_ml
    assert m_adapt.energy_used_wh < m_fixed.energy_used_wh
