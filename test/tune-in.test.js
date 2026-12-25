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

import { milestoneReasons } from '../src/tune-in.js';

test('independent milestones in a blowout, with stable keys', () => {
  const state = { ...tie, fieldingRuns: 11, pitcher: { id: 9, hits: 0, outs: 18, strikeouts: 14 } };
  assert.equal(tuneInReason(state), null);
  assert.deepEqual(milestoneReasons(state).map(r => r.key), ['9-no-hit', '9-14k']);
  assert.deepEqual(milestoneReasons({ ...state, complete: true }), []);
  assert.deepEqual(milestoneReasons({ ...tie, pitcher: { id: 9, hits: 0, outs: 17, strikeouts: 13 } }), []);
  assert.deepEqual(milestoneReasons({ ...tie, pitcher: { id: 9, hits: 1, outs: 18 } }), []);
});

test('only three distinct hit types qualify for a cycle watch', () => {
  const hitTypes = ['single', 'single', 'double'];
  const state = { ...tie, batter: { id: 7, hitTypes } };
  assert.deepEqual(milestoneReasons(state), []);
  hitTypes.push('home run');
  assert.match(milestoneReasons(state)[0].text, /triple/);
  hitTypes.push('triple');
  assert.deepEqual(milestoneReasons(state), []);
});
