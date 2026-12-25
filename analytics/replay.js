// Replay normalized pre-appearance snapshots without treating LI as an input.
import { readFileSync } from 'node:fs';
import { tuneInReason } from '../src/tune-in.js';

const rows = JSON.parse(readFileSync(process.argv[2] === '-' ? 0 : process.argv[2], 'utf8'));
const result = ['game,pa,high,flag'];
for (const { game, pa, inning, outs, deficit, second, third, high } of rows) {
  if (!/^[\w.-]+$/.test(game ?? '') || !Number.isInteger(pa) || pa < 1 ||
      !Number.isInteger(inning) || inning < 1 || ![0,1,2].includes(outs) ||
      !Number.isInteger(deficit) || typeof second !== 'boolean' || typeof third !== 'boolean' ||
      typeof high !== 'boolean') {
    throw new Error(`Invalid row at ${game} / ${pa}`);
  }
  // Only the difference between the two scores affects the rule.
  const state = { live: true, complete: false, inning, outs, second, third,
    battingRuns: Math.max(-deficit, 0), fieldingRuns: Math.max(deficit, 0) };
  const flag = Boolean(tuneInReason(state));
  result.push([game, pa, Number(high), Number(flag)].join(','));
}
console.log(result.join('\n'));
