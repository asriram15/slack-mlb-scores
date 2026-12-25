// Input is a validated snapshot. Freshness and delivery belong to the watcher.
export function tuneInReason(state) {
  if (!state) return null;
  const { live, complete, inning, outs, battingRuns, fieldingRuns, second, third } = state;
  if (live !== true || complete !== false || !Number.isInteger(inning) || inning < 7 ||
      ![0, 1, 2].includes(outs) || ![battingRuns, fieldingRuns].every(n => Number.isInteger(n) && n >= 0) ||
      typeof second !== 'boolean' || typeof third !== 'boolean' || !(second || third)) return null;

  const deficit = fieldingRuns - battingRuns;
  if (deficit !== 0 && deficit !== 1) return null;
  return (deficit ? 'Tying' : 'Go-ahead') + ' run on ' + (third ? 'third' : 'second');
}
