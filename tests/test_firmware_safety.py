from firmware.safety_controller import SafetyController, SensorFrame


def _nominal_sensors() -> SensorFrame:
    return SensorFrame(
        edge_mm=(20.0, 20.0, 20.0, 20.0),
        edge_healthy=(True, True, True, True),
        tilt_deg=10.0,
        encoder_mps=0.20,
        imu_mps=0.20,
        brush_current_ma=400.0,
        battery_v=11.4,
        estop_pressed=False,
        heartbeat_age_ms=50.0,
    )


def test_nominal_motion_and_crack_water_lockout():
    ctrl = SafetyController()
    cmd = ctrl.evaluate(_nominal_sensors(), 0.5, 0.5, 0.6, True, crack_suspected=False)
    assert not cmd.safe_stopped
    assert cmd.pump_on is True

    cmd_crack = ctrl.evaluate(_nominal_sensors(), 0.5, 0.5, 0.6, True, crack_suspected=True)
    assert not cmd_crack.safe_stopped
    assert cmd_crack.pump_on is False


def test_all_safety_stops():
    ctrl = SafetyController()
    cases = [
        ("estop", {"estop_pressed": True}),
        ("lost_heartbeat", {"heartbeat_age_ms": 600.0}),
        ("edge_sensor_fault", {"edge_healthy": (True, False, True, True)}),
        ("edge_detected", {"edge_mm": (20.0, 55.0, 20.0, 20.0)}),
        ("excess_tilt", {"tilt_deg": 25.0}),
        ("wheel_slip", {"imu_mps": 0.02}),
        ("motor_stall", {"brush_current_ma": 1500.0}),
        ("low_battery", {"battery_v": 9.5}),
    ]
    for expected_reason, override in cases:
        s = _nominal_sensors()
        for k, v in override.items():
            setattr(s, k, v)
        cmd = ctrl.evaluate(s, 0.8, 0.8, 0.8, True)
        assert cmd.safe_stopped is True
        assert cmd.reason == expected_reason
        assert cmd.left_pwm == 0.0 and cmd.brush_pwm == 0.0 and cmd.pump_on is False
