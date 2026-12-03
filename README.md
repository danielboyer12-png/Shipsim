# Ship Simulator (working title)

A modern-day ship simulator for Android, built in Godot 4.7.2. It reuses the sea from
"A Captain's Commission: 1805" (the Gerstner waves in `sea/waves.gd` and the water shading).

## What is here
- `world/world_data.gd` reads the bundled whole-Earth seabed and coast packs (world_1m.swld, coast_15s.swld; about 285 MB, kept outside git).
- `ships/specs.json` holds the six starter ships: rescue RIB, pilot boat, ASD harbour tug, car and passenger ferry, coastal cargo ship, feeder container ship.
- `ships/vessel_sim.gd` is the manoeuvring model: hull forces from Clarke (1983), cross-flow drag, resistance calibrated to each ship's top speed, propellers with rudders and prop walk, azimuth pods, waterjets, outboards, bow thrusters, wind, shallow water, squat, grounding, and heave, pitch and roll on the recovered waves.
- `ships/hull_builder.gd` builds each ship's 3D model from its spec.
- `game/sea_trial.gd` is a drivable scene over real seabed (starts in Kingston Harbour), with a floating origin and time compression that leaves the waves at 1x.

## Controls (desktop test)
W/S telegraph, A/D rudder, X midships, Q/E bow thruster, Z autopilot, 1-6 change ship, T time compression, C camera.

## Tests
- `godot --headless -s tests/trials.gd` runs sea trials (top speed, turning circle, crash stop, bollard pull).
- `godot --headless -s tests/test_world.gd` samples the world data.
- `tests/render_ships.gd`, `tests/showcase.gd` and `tests/drive_trial.gd` render previews (need a display).

Put world_1m.swld and coast_15s.swld in `world/` before running.
