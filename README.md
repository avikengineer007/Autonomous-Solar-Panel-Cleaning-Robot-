# Autonomous Solar Panel Cleaning Robot with Dirt-Adaptive Operation

## Quick Start
```powershell
python -m pytest -v
python demo.py
uvicorn dashboard.app:app --reload
```

## Project Structure
- `sim/panel_sim.py` — Phase 1: 2D panel simulator (dirt patches, 4-corner edge sensors, slip, faults)
- `firmware/esp32_safety.ino` — Phase 2: ESP32 real-time safety & motor firmware (**UNVERIFIED on hardware**)
- `firmware/safety_controller.py` — Host-testable Python reference of ESP32 safety logic
- `vision/dirt_scorer.py` — Phase 3: Classical CV vs. RandomForest dirt scorer + crack detector
- `control/adaptive_controller.py` — Phase 4: Boustrophedon coverage + adaptive cleaning + dock return
- `tests/` — Automated pytest suite covering Phases 1–5
- `demo.py` & `dashboard/app.py` — Phase 6: Mission runner, JSON logger, and FastAPI dashboard

## Hardware Verification Checklist (UNVERIFIED)
1. Flash `firmware/esp32_safety.ino` to ESP32 DevKit V1.
2. **E-Stop & Heartbeat Test:** Verify `{"safe_stop":"estop"}` on E-stop press and `{"safe_stop":"lost_heartbeat"}` within 500 ms of stopping serial `HB` messages.
3. **Edge Sensor Test:** Lift each of the 4 VL53L0X sensors >45 mm over the panel edge and confirm immediate motor/brush/pump cutoff.
4. **Flat & Tethered Tilt Test:** Run on a flat floor with barriers first, then on a 10°–20° dummy panel with a safety tether.
