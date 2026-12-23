"""
Phase 4: Coverage Planning & Dirt-Adaptive Cleaning Control.
"""

from dataclasses import dataclass, field
import math
from sim.panel_sim import PanelSimulator, DirtType


@dataclass
class CleaningMetrics:
    coverage_pct: float
    dirt_removal_pct: float
    water_used_ml: float
    energy_used_wh: float
    elapsed_s: float
    flagged_cells: list[tuple[int, int, str]] = field(default_factory=list)
    returned_to_dock: bool = False


def generate_boustrophedon_waypoints(
    sim: PanelSimulator,
) -> list[tuple[int, int, float, float]]:
    """
    Generate back-and-forth (row, col, x_m, y_m) waypoints.
    Clamps coordinates inside safe margin so 4-corner edge sensors stay on panel.
    """
    margin = sim.cfg.robot_radius_m * 1.45 + 0.005
    waypoints = []
    for r in range(sim.rows):
        cols = range(sim.cols) if r % 2 == 0 else range(sim.cols - 1, -1, -1)
        for c in cols:
            x = min(sim.cfg.panel_width_m - margin, max(margin, (c + 0.5) * sim.cfg.cell_size_m))
            y = min(sim.cfg.panel_height_m - margin, max(margin, (r + 0.5) * sim.cfg.cell_size_m))
            waypoints.append((r, c, x, y))
    return waypoints


def select_cleaning_action(
    dirt_score: float,
    crack_suspected: bool,
    adaptive: bool = True,
) -> tuple[float, float, bool]:
    """
    Returns (drive_speed_mps, brush_pwm, pump_on).
    """
    if not adaptive:
        # Fixed-intensity baseline: always brush + mist
        return 0.16, 0.9, (not crack_suspected)

    if dirt_score < 0.15:
        return 0.24, 0.0, False  # Clean: skip
    elif dirt_score < 0.40:
        return 0.20, 0.55, False  # Light: dry brush
    elif dirt_score < 0.70:
        return 0.14, 0.75, False  # Medium: slow brush
    else:
        return 0.12, 1.0, (not crack_suspected)  # Heavy: mist + max brush


def _drive_to(
    sim: PanelSimulator,
    tx: float,
    ty: float,
    speed: float,
    brush_pwm: float,
    pump_on: bool,
    max_steps: int = 80,
) -> bool:
    for _ in range(max_steps):
        dx = tx - sim.state.x
        dy = ty - sim.state.y
        dist = math.hypot(dx, dy)
        if dist < 0.025:
            return True
        target_theta = math.atan2(dy, dx)
        err = (target_theta - sim.state.theta + math.pi) % (2 * math.pi) - math.pi
        omega = max(-4.0, min(4.0, 5.0 * err))
        vx = speed if abs(err) < 0.4 else 0.0
        st = sim.step(vx, omega, brush_pwm=brush_pwm, pump_on=pump_on)
        if st.is_stopped:
            return False
    return True


def run_cleaning_mission(
    sim: PanelSimulator,
    adaptive: bool = True,
    max_retries: int = 2,
) -> CleaningMetrics:
    """Execute full coverage + adaptive cleaning + recheck + dock return."""
    initial_dirt = sim.total_dirt()
    waypoints = generate_boustrophedon_waypoints(sim)
    flagged: list[tuple[int, int, str]] = []

    for r, c, x, y in waypoints:
        if sim.state.battery_wh <= sim.cfg.low_battery_wh * 1.1:
            break

        for attempt in range(max_retries + 1):
            score = float(sim.dirt_grid[r, c])
            crack = sim.dirt_type_grid[r, c] == DirtType.CRACK.value
            speed, brush, pump = select_cleaning_action(score, crack, adaptive=adaptive)

            ok = _drive_to(sim, x, y, speed, brush, pump)
            if not ok:
                break

            # Dwell briefly to clean if needed
            if brush > 0.0:
                dwell = 4 if score >= 0.70 else 2
                for _ in range(dwell):
                    sim.step(0.0, 0.0, brush_pwm=brush, pump_on=pump)

            # Recheck cell
            new_score = float(sim.dirt_grid[r, c])
            if new_score < 0.20 or not adaptive:
                break
            if attempt == max_retries:
                reason = "crack" if crack else "stubborn_spot"
                flagged.append((r, c, reason))

    # Return to dock (0.10, 0.10)
    dock_ok = _drive_to(sim, 0.10, 0.10, 0.22, 0.0, False, max_steps=150)

    final_dirt = sim.total_dirt()
    removal_pct = (
        100.0 * (initial_dirt - final_dirt) / initial_dirt if initial_dirt > 0 else 100.0
    )

    return CleaningMetrics(
        coverage_pct=100.0 * sim.coverage_ratio(),
        dirt_removal_pct=removal_pct,
        water_used_ml=sim.state.water_used_ml,
        energy_used_wh=sim.state.energy_used_wh,
        elapsed_s=sim.state.elapsed_s,
        flagged_cells=flagged,
        returned_to_dock=dock_ok,
    )
