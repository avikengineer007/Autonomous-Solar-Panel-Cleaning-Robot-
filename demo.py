"""
Phase 6: End-to-End Demo Script & Telemetry Logger.
Runs adaptive vs. fixed-intensity cleaning on identical soiling,
logs results to logs/mission_log.json, and prints measured acceptance metrics.
"""

import json
from pathlib import Path
from sim.panel_sim import PanelSimulator, SimConfig
from control.adaptive_controller import run_cleaning_mission


def main() -> None:
    cfg = SimConfig(seed=42, tilt_deg=10.0)

    sim_adapt = PanelSimulator(cfg)
    sim_adapt.populate_dirt(dust_patches=5, mud_patches=2, bird_droppings=1)
    m_adapt = run_cleaning_mission(sim_adapt, adaptive=True)

    sim_fixed = PanelSimulator(cfg)
    sim_fixed.populate_dirt(dust_patches=5, mud_patches=2, bird_droppings=1)
    m_fixed = run_cleaning_mission(sim_fixed, adaptive=False)

    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    payload = {
        "adaptive": {
            "coverage_pct": round(m_adapt.coverage_pct, 2),
            "dirt_removal_pct": round(m_adapt.dirt_removal_pct, 2),
            "water_used_ml": round(m_adapt.water_used_ml, 3),
            "energy_used_wh": round(m_adapt.energy_used_wh, 4),
            "elapsed_s": round(m_adapt.elapsed_s, 2),
            "edge_crossings": sim_adapt.edge_crossings,
            "returned_to_dock": m_adapt.returned_to_dock,
            "flagged_cells": m_adapt.flagged_cells,
        },
        "fixed_intensity": {
            "coverage_pct": round(m_fixed.coverage_pct, 2),
            "dirt_removal_pct": round(m_fixed.dirt_removal_pct, 2),
            "water_used_ml": round(m_fixed.water_used_ml, 3),
            "energy_used_wh": round(m_fixed.energy_used_wh, 4),
            "elapsed_s": round(m_fixed.elapsed_s, 2),
            "edge_crossings": sim_fixed.edge_crossings,
            "returned_to_dock": m_fixed.returned_to_dock,
        },
    }
    (log_dir / "mission_log.json").write_text(json.dumps(payload, indent=2))
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
