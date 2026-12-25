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

// The caller supplies current-game stats and a validated, active matchup.
// Return stable milestone keys so a watcher can suppress repeat notifications.
export function milestoneReasons(state) {
  if (!state || state.live !== true || state.complete !== false) return [];
  const { pitcher, batter } = state;
  const reasons = [];
  const reached = (value, target) => Number.isInteger(value) && value >= target;
  if (pitcher?.id && reached(pitcher.outs, 18) && pitcher.hits === 0)
    reasons.push({ key: pitcher.id + '-no-hit', text: 'No hits allowed through six or more innings' });
  if (pitcher?.id && reached(pitcher.strikeouts, 14))
    reasons.push({ key: pitcher.id + '-14k', text: pitcher.strikeouts + ' strikeouts and still pitching' });
  if (batter?.id && Array.isArray(batter.hitTypes)) {
    const missing = ['single', 'double', 'triple', 'home run'].filter(hit => !batter.hitTypes.includes(hit));
    if (missing.length === 1)
      reasons.push({ key: batter.id + '-cycle', text: 'At bat needing a ' + missing[0] + ' for the cycle' });
  }
  return reasons;
}
