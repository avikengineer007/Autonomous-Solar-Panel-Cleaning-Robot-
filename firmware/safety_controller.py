"""
Host-testable reference implementation of the ESP32 real-time safety controller.
Mirrors the exact safety rules in firmware/esp32_safety.ino.
"""

from dataclasses import dataclass


@dataclass
class SensorFrame:
    edge_mm: tuple[float, float, float, float]  # FL, FR, RL, RR
    edge_healthy: tuple[bool, bool, bool, bool]
    tilt_deg: float
    encoder_mps: float
    imu_mps: float
    brush_current_ma: float
    battery_v: float
    estop_pressed: bool
    heartbeat_age_ms: float


@dataclass
class ActuatorCommand:
    left_pwm: float
    right_pwm: float
    brush_pwm: float
    pump_on: bool
    safe_stopped: bool
    reason: str


class SafetyController:
    EDGE_DROPOFF_MM = 45.0
    MAX_TILT_DEG = 22.0
    MAX_SLIP_DIFF_MPS = 0.12
    MAX_BRUSH_CURRENT_MA = 1200.0
    MIN_BATTERY_V = 9.9
    HEARTBEAT_TIMEOUT_MS = 500.0

    def evaluate(
        self,
        sensors: SensorFrame,
        req_left: float,
        req_right: float,
        req_brush: float,
        req_pump: bool,
        crack_suspected: bool = False,
    ) -> ActuatorCommand:
        def stop(reason: str) -> ActuatorCommand:
            return ActuatorCommand(0.0, 0.0, 0.0, False, True, reason)

        if sensors.estop_pressed:
            return stop("estop")
        if sensors.heartbeat_age_ms > self.HEARTBEAT_TIMEOUT_MS:
            return stop("lost_heartbeat")
        if not all(sensors.edge_healthy):
            return stop("edge_sensor_fault")
        if any(d > self.EDGE_DROPOFF_MM for d in sensors.edge_mm):
            return stop("edge_detected")
        if abs(sensors.tilt_deg) > self.MAX_TILT_DEG:
            return stop("excess_tilt")
        if abs(sensors.encoder_mps - sensors.imu_mps) > self.MAX_SLIP_DIFF_MPS:
            return stop("wheel_slip")
        if sensors.brush_current_ma > self.MAX_BRUSH_CURRENT_MA:
            return stop("motor_stall")
        if sensors.battery_v < self.MIN_BATTERY_V:
            return stop("low_battery")

        # Non-negotiable: no water if a cracked panel is suspected
        pump_allowed = req_pump and (not crack_suspected)
        return ActuatorCommand(
            left_pwm=max(-1.0, min(1.0, req_left)),
            right_pwm=max(-1.0, min(1.0, req_right)),
            brush_pwm=max(0.0, min(1.0, req_brush)),
            pump_on=pump_allowed,
            safe_stopped=False,
            reason="ok",
        )
