import pytest
from sim.panel_sim import PanelSimulator, SimConfig, FaultType


def test_simulator_initialization_and_dirt():
    sim = PanelSimulator(SimConfig())
    sim.populate_dirt(dust_patches=4, mud_patches=2)
    assert sim.rows == 12
    assert sim.cols == 20
    assert sim.total_dirt() > 0.0


def test_200_edge_approaches_zero_crossings():
    """Acceptance target: No edge crossings in 200 edge approaches."""
    sim = PanelSimulator(SimConfig())
    for i in range(200):
        # Reset near right edge and drive toward it
        sim.state.x = sim.cfg.panel_width_m - 0.07
        sim.state.y = 0.30
        sim.state.theta = 0.0
        sim.state.is_stopped = False
        for _ in range(20):
            st = sim.step(cmd_vx=0.2, cmd_omega=0.0)
            if st.is_stopped:
                break
        assert st.is_stopped, f"Robot did not stop at edge on approach {i}"
    assert sim.edge_crossings == 0


@pytest.mark.parametrize(
    "fault",
    [
        FaultType.EDGE_SENSOR_FAULT,
        FaultType.EXCESS_TILT,
        FaultType.WHEEL_SLIP,
        FaultType.MOTOR_STALL,
        FaultType.LOW_BATTERY,
        FaultType.LOST_HEARTBEAT,
    ],
)
def test_every_injected_fault_ends_in_safe_stop(fault: FaultType):
    """Acceptance target: Every injected fault ends in a safe stop."""
    sim = PanelSimulator(SimConfig())
    sim.inject_fault(fault)
    st = sim.step(cmd_vx=0.2, cmd_omega=0.0, brush_pwm=0.8, pump_on=True)
    assert st.is_stopped is True
    assert st.vx == 0.0
    assert st.omega == 0.0
    assert st.brush_pwm == 0.0
    assert st.pump_on is False
    assert st.stop_reason == fault.value
