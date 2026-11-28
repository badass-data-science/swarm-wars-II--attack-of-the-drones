// Simulation version fingerprint, stamped into replays, telemetry, study
// bundles and Swarm Lab results. A seed reproduces a fight only with the same
// simulation code and settings, so files carry this fingerprint and the game
// warns when a file was recorded with a different one.
//
// No build step: at load time we fetch and hash (FNV-1a, 32-bit) the source
// text of the simulation modules listed below, plus the tunables in CONFIG.
// The list is explicit so every page (game, Swarm Lab, tests) gets the same
// fingerprint for the same code; scripts/check.sh fails if a module in a
// simulation directory is missing from it. UI, HUD, audio, menus and input
// code are excluded so cosmetic changes don't trigger false warnings.
import { CONFIG } from '../config.js';

// Modules that affect the simulation's outcome (paths relative to the repo root).
export const SIM_FILES = [
  'src/ai/FighterAI.js', 'src/ai/steering.js',
  'src/combat/Projectiles.js', 'src/combat/Weapons.js', 'src/combat/ballistics.js', 'src/combat/guidance.js',
  'src/core/Events.js', 'src/core/World.js', 'src/core/math.js', 'src/core/rng.js', 'src/core/units.js',
  'src/entities/PlayerController.js', 'src/entities/Ship.js', 'src/entities/Targeting.js',
  'src/flight/FlightModel.js', 'src/flight/Pilot.js',
  'src/swarm/Comms.js', 'src/swarm/DroneController.js', 'src/swarm/Flock.js', 'src/swarm/Squad.js', 'src/swarm/metrics.js',
  'src/config.js', 'src/game/Game.js', 'src/game/Waves.js', 'src/game/factory.js', 'src/game/FlightSchool.js',
  'src/research/Experiment.js', 'src/research/Replay.js', 'vendor/three.module.min.js',
];

function fnv1a(str, h = 0x811c9dc5) {
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
  return h >>> 0;
}

const hex = (h) => h.toString(16).padStart(8, '0');

const ROOT = new URL('../../', import.meta.url); // repo root, wherever the page is served from

async function compute() {
  const configHash = hex(fnv1a(JSON.stringify(CONFIG)));
  try {
    let h = 0x811c9dc5;
    for (const f of SIM_FILES) {
      const res = await fetch(new URL(f, ROOT), { cache: 'force-cache' });
      if (!res.ok) throw new Error(`${f}: ${res.status}`);
      h = fnv1a(f, h); h = fnv1a(await res.text(), h);
    }
    return { id: `sim-${hex(h)}-cfg-${configHash}`, files: SIM_FILES.length, configHash };
  } catch {
    return { id: `sim-unknown-cfg-${configHash}`, files: 0, configHash };
  }
}

/** { id, files, configHash }: id is "sim-<code hash>-cfg-<config hash>". */
export const SIM_VERSION = await compute();

/** Compare a file's recorded version with this page's: null if they match, else a short explanation. */
export function versionMismatch(recorded) {
  if (!recorded) return 'This file was recorded before version stamping, so it may not reproduce exactly.';
  if (recorded === SIM_VERSION.id) return null;
  return `This file was recorded with simulation version ${recorded}; this page is ${SIM_VERSION.id}. It may not reproduce exactly.`;
}
