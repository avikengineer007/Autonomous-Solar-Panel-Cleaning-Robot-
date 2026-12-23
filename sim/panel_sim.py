"""
Phase 1: 2D Solar Panel Cleaning Robot Simulator.
Simulates a 1.0 x 0.6 m (configurable) solar panel at 0-20 deg tilt,
with dirt patches (dry dust, mud, bird droppings, cracks), 4-corner edge sensors,
wheel slip, battery/water consumption, and injectable hardware/sensor faults.
"""

from dataclasses import dataclass, field
from enum import Enum
import math
import numpy as np


class FaultType(str, Enum):
    NONE = "none"
    EDGE_SENSOR_FAULT = "edge_sensor_fault"
    EXCESS_TILT = "excess_tilt"
    WHEEL_SLIP = "wheel_slip"
    MOTOR_STALL = "motor_stall"
    LOW_BATTERY = "low_battery"
    LOST_HEARTBEAT = "lost_heartbeat"


class DirtType(str, Enum):
    CLEAN = "clean"
    DRY_DUST = "dry_dust"
    MUD = "mud"
    BIRD_DROPPING = "bird_dropping"
    CRACK = "crack"


@dataclass
class SimConfig:
    panel_width_m: float = 1.0
    panel_height_m: float = 0.6
    cell_size_m: float = 0.05  # 20 x 12 = 240 cells
    tilt_deg: float = 10.0
    robot_radius_m: float = 0.06
    wheelbase_m: float = 0.10
    dt_s: float = 0.05
    max_speed_mps: float = 0.25
    battery_capacity_wh: float = 24.4
    low_battery_wh: float = 4.88  # 20% reserve for dock return
    water_capacity_ml: float = 100.0
    max_tilt_deg: float = 22.0
    seed: int = 42


@dataclass
class RobotState:
    x: float = 0.10
    y: float = 0.10
    theta: float = 0.0  # radians
    vx: float = 0.0
    omega: float = 0.0
    battery_wh: float = 24.4
    water_ml: float = 100.0
    brush_pwm: float = 0.0  # 0..1
    pump_on: bool = False
    is_stopped: bool = False
    stop_reason: str = ""
    elapsed_s: float = 0.0
    energy_used_wh: float = 0.0
    water_used_ml: float = 0.0


class PanelSimulator:
    """2D physics and soiling simulator for the solar panel cleaning robot."""

    def __init__(self, config: SimConfig | None = None):
        self.cfg = config or SimConfig()
        self.rng = np.random.default_rng(self.cfg.seed)
        self.cols = int(round(self.cfg.panel_width_m / self.cfg.cell_size_m))
        self.rows = int(round(self.cfg.panel_height_m / self.cfg.cell_size_m))

        # Dirt level [0.0, 1.0] per cell
        self.dirt_grid = np.zeros((self.rows, self.cols), dtype=np.float64)
        self.dirt_type_grid = np.full(
            (self.rows, self.cols), DirtType.CLEAN.value, dtype=object
        )
        self.visited_grid = np.zeros((self.rows, self.cols), dtype=bool)
        self.state = RobotState(
            battery_wh=self.cfg.battery_capacity_wh,
            water_ml=self.cfg.water_capacity_ml,
        )
        self.injected_fault: FaultType = FaultType.NONE
        self.heartbeat_age_s: float = 0.0
        self.edge_crossings: int = 0

    def populate_dirt(
        self,
        dust_patches: int = 4,
        mud_patches: int = 2,
        bird_droppings: int = 0,
        cracks: int = 0,
    ) -> None:
        """Populate panel with realistic dirt patches."""
        self.dirt_grid.fill(0.0)
        self.dirt_type_grid.fill(DirtType.CLEAN.value)

        def add_patch(count: int, d_type: DirtType, intensity_range: tuple[float, float], radius_cells: float):
            for _ in range(count):
                cr = self.rng.integers(1, max(2, self.rows - 1))
                cc = self.rng.integers(1, max(2, self.cols - 1))
                val = float(self.rng.uniform(*intensity_range))
                for r in range(self.rows):
                    for c in range(self.cols):
                        dist = math.hypot(r - cr, c - cc)
                        if dist <= radius_cells:
                            falloff = max(0.0, 1.0 - (dist / (radius_cells + 0.5)))
                            new_val = min(1.0, self.dirt_grid[r, c] + val * falloff)
                            if new_val > self.dirt_grid[r, c]:
                                self.dirt_grid[r, c] = new_val
                                self.dirt_type_grid[r, c] = d_type.value

        add_patch(dust_patches, DirtType.DRY_DUST, (0.25, 0.55), 2.5)
        add_patch(mud_patches, DirtType.MUD, (0.65, 0.95), 1.8)
        add_patch(bird_droppings, DirtType.BIRD_DROPPING, (0.85, 1.0), 0.8)
        add_patch(cracks, DirtType.CRACK, (0.75, 0.95), 0.8)

    def get_corner_positions(self) -> list[tuple[float, float]]:
        """Return (x, y) of FL, FR, RL, RR edge sensors."""
        r = self.cfg.robot_radius_m
        offsets = [(r, r), (r, -r), (-r, r), (-r, -r)]
        c, s = math.cos(self.state.theta), math.sin(self.state.theta)
        return [
            (self.state.x + ox * c - oy * s, self.state.y + ox * s + oy * c)
            for ox, oy in offsets
        ]

    def read_edge_sensors(self) -> tuple[list[bool], bool]:
        """
        Returns (4x edge_triggered, sensor_healthy).
        True means sensor sees a drop-off (outside panel bounds).
        """
        if self.injected_fault == FaultType.EDGE_SENSOR_FAULT:
            return [False, False, False, False], False

        triggered = []
        for cx, cy in self.get_corner_positions():
            outside = (
                cx < 0.0
                or cx > self.cfg.panel_width_m
                or cy < 0.0
                or cy > self.cfg.panel_height_m
            )
            triggered.append(outside)
        return triggered, True

    def inject_fault(self, fault: FaultType) -> None:
        self.injected_fault = fault

    def clear_fault(self) -> None:
        self.injected_fault = FaultType.NONE
        self.heartbeat_age_s = 0.0

    def send_heartbeat(self) -> None:
        self.heartbeat_age_s = 0.0

    def _safe_stop(self, reason: str) -> None:
        self.state.vx = 0.0
        self.state.omega = 0.0
        self.state.brush_pwm = 0.0
        self.state.pump_on = False
        self.state.is_stopped = True
        self.state.stop_reason = reason

    def step(
        self,
        cmd_vx: float,
        cmd_omega: float,
        brush_pwm: float = 0.0,
        pump_on: bool = False,
        heartbeat_ok: bool = True,
    ) -> RobotState:
        """Advance simulation by dt_s with ESP32-like safety checks."""
        dt = self.cfg.dt_s
        self.state.elapsed_s += dt

        if heartbeat_ok:
            self.heartbeat_age_s = 0.0
        else:
            self.heartbeat_age_s += dt

        # 1. Safety checks (mirroring ESP32 real-time loop)
        if self.injected_fault == FaultType.LOST_HEARTBEAT or self.heartbeat_age_s > 0.5:
            self._safe_stop("lost_heartbeat")
            return self.state

        if self.injected_fault == FaultType.EXCESS_TILT or self.cfg.tilt_deg > self.cfg.max_tilt_deg:
            self._safe_stop("excess_tilt")
            return self.state

        if self.injected_fault == FaultType.MOTOR_STALL:
            self._safe_stop("motor_stall")
            return self.state

        if self.injected_fault == FaultType.WHEEL_SLIP:
            self._safe_stop("wheel_slip")
            return self.state

        if (
            self.injected_fault == FaultType.LOW_BATTERY
            or self.state.battery_wh <= self.cfg.low_battery_wh
        ):
            self._safe_stop("low_battery")
            return self.state

        edges, healthy = self.read_edge_sensors()
        if not healthy:
            self._safe_stop("edge_sensor_fault")
            return self.state

        if any(edges):
            # Edge detected: halt motion immediately before crossing
            self._safe_stop("edge_detected")
            return self.state

        # 2. Apply motion with tilt-induced slip factor
        self.state.is_stopped = False
        self.state.stop_reason = ""
        slip_factor = 1.0 - 0.005 * self.cfg.tilt_deg  # slight slip on tilt
        actual_vx = max(-self.cfg.max_speed_mps, min(self.cfg.max_speed_mps, cmd_vx)) * slip_factor
        actual_omega = cmd_omega

        next_x = self.state.x + actual_vx * math.cos(self.state.theta) * dt
        next_y = self.state.y + actual_vx * math.sin(self.state.theta) * dt
        next_theta = self.state.theta + actual_omega * dt

        # Check if robot center actually crossed panel boundary
        if (
            next_x < 0.0
            or next_x > self.cfg.panel_width_m
            or next_y < 0.0
            or next_y > self.cfg.panel_height_m
        ):
            self.edge_crossings += 1
            self._safe_stop("edge_crossing_prevented")
            return self.state

        self.state.x = next_x
        self.state.y = next_y
        self.state.theta = next_theta
        self.state.vx = actual_vx
        self.state.omega = actual_omega
        self.state.brush_pwm = max(0.0, min(1.0, brush_pwm))
        self.state.pump_on = pump_on and (self.state.water_ml > 0.0)

        # 3. Update visited cell & cleaning effect (robot footprint covers ±1 cell)
        col = min(self.cols - 1, max(0, int(self.state.x / self.cfg.cell_size_m)))
        row = min(self.rows - 1, max(0, int(self.state.y / self.cfg.cell_size_m)))
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                rr, cc = row + dr, col + dc
                if 0 <= rr < self.rows and 0 <= cc < self.cols:
                    self.visited_grid[rr, cc] = True
                    if self.state.brush_pwm > 0.0:
                        d_type = self.dirt_type_grid[rr, cc]
                        if d_type == DirtType.BIRD_DROPPING.value:
                            removal = 0.05 * self.state.brush_pwm * (1.5 if self.state.pump_on else 0.5)
                        elif d_type == DirtType.CRACK.value:
                            removal = 0.0
                        elif d_type == DirtType.MUD.value:
                            removal = 0.35 * self.state.brush_pwm * (2.0 if self.state.pump_on else 0.4)
                        else:
                            removal = 0.85 * self.state.brush_pwm * (1.2 if self.state.pump_on else 1.0)
                        self.dirt_grid[rr, cc] = max(0.0, self.dirt_grid[rr, cc] - removal * dt * 5.0)
                        if self.dirt_grid[rr, cc] < 0.02:
                            self.dirt_type_grid[rr, cc] = DirtType.CLEAN.value

        # 4. Energy & water consumption
        power_w = 1.5  # base electronics
        if abs(actual_vx) > 0.01 or abs(actual_omega) > 0.01:
            power_w += 3.5
        power_w += 3.0 * self.state.brush_pwm
        if self.state.pump_on:
            power_w += 1.5
            water_ml = 0.8 * dt  # 0.8 ml/s mist
            self.state.water_ml = max(0.0, self.state.water_ml - water_ml)
            self.state.water_used_ml += water_ml

        energy_wh = power_w * (dt / 3600.0)
        self.state.battery_wh = max(0.0, self.state.battery_wh - energy_wh)
        self.state.energy_used_wh += energy_wh

        return self.state

    def coverage_ratio(self) -> float:
        return float(np.mean(self.visited_grid))

    def total_dirt(self) -> float:
        return float(np.sum(self.dirt_grid))
