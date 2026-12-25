import test from 'node:test';
import assert from 'node:assert/strict';
import { tuneInReason } from '../src/tune-in.js';

const tie = { live: true, complete: false, inning: 7, outs: 2, battingRuns: 3,
  fieldingRuns: 3, second: true, third: false };

test('runner advances into scoring position without a score change', () => {
  assert.equal(tuneInReason({ ...tie, second: false }), null);
  assert.equal(tuneInReason(tie), 'Go-ahead run on second');
});

test('extra innings with tying run on third', () => {
  assert.equal(tuneInReason({ ...tie, inning: 10, third: true, fieldingRuns: 4 }), 'Tying run on third');
});

test('skip early, invalid, inactive or out-of-scope states', () => {
  for (const change of [{ inning: 6 }, { outs: 3 }, { live: false }, { complete: true },
    { complete: undefined }, { second: undefined }, { battingRuns: null },
    { battingRuns: 4 }, { fieldingRuns: 5 }]) {
    assert.equal(tuneInReason({ ...tie, ...change }), null);
  }
});
