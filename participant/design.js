"use strict";

(() => {
  const version = "1.1";
  const sequences = [
    { label: "A", firstSet: "X", layouts: ["unified", "side_by_side"] },
    { label: "B", firstSet: "X", layouts: ["side_by_side", "unified"] },
    { label: "C", firstSet: "Y", layouts: ["unified", "side_by_side"] },
    { label: "D", firstSet: "Y", layouts: ["side_by_side", "unified"] },
  ];
  const labels = { unified: "Unified", side_by_side: "Side by side" };
  const seedFor = (track, slot) => 20261217 + (track === "code" ? 10000 : 20000) + slot;

  function shuffle(items, seed) {
    // 32-bit linear congruential generator, used only for reproducible shuffles.
    const result = [...items];
    let state = seed >>> 0;
    for (let i = result.length - 1; i > 0; i--) {
      state = (Math.imul(1664525, state) + 1013904223) >>> 0;
      const index = Math.floor(state / 4294967296 * (i + 1));
      [result[i], result[index]] = [result[index], result[i]];
    }
    return result;
  }

  function schedule(track, slot) {
    const sequence = sequences[(slot - 1) % sequences.length];
    const seed = seedFor(track, slot);
    const blocks = sequence.layouts.map((layout, blockIndex) => {
      const tasks = scenarios.tasks.filter(task => (task.set === sequence.firstSet) === (blockIndex === 0));
      return { layout, tasks: shuffle(tasks, seed + 65537 * blockIndex) };
    });
    return { sequence: sequence.label, seed, blocks };
  }

  globalThis.design = { version, labels, schedule };
})();
