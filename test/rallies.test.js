import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { alertLI, createRallySender, liveCandidate } from '../src/rallies.js';
import { pollRallies } from '../src/rally-watcher.js';

function mockSlack() {
  const messages = [];
  return {
    messages,
    post: async payload => {
      messages.push(payload);
      return { ok: true, ts: String(messages.length) };
    },
    channel: 'scores',
  };
}

const initial = {
  inning: 8, side: 'Top', gamePk: 123, atBat: 57, li: 1.85,
  awayTeam: 'MIL', homeTeam: 'COL', away: 3, home: 3, bases: 2, outs: 1,
};

test('new roots per game and half, replies always point to the original parent across restarts', async t => {
  const dir = mkdtempSync(join(tmpdir(), 'li-test-'));
  t.after(() => rmSync(dir, { recursive: true }));
  const slack = { ...mockSlack(), path: join(dir, 'threads.json') };
  const send = createRallySender(slack);
  assert.equal(await send({ ...initial, li: 1.8499 }), false);
  assert.equal(await send(initial), true);
  assert.equal(await send({ ...initial, li: 4 }), false); // same batter turn
  assert.equal(await send({ ...initial, atBat: 58, li: 3.3499 }), false);
  assert.equal(await send({ ...initial, atBat: 59, li: 3.35 }), true);
  const resumed = createRallySender(slack);
  assert.equal(await resumed({ ...initial, atBat: 60, li: 1.2 }), false);
  assert.equal(await resumed({ ...initial, atBat: 61, li: 4.5 }), false);
  assert.equal(await resumed({ ...initial, atBat: 62, li: 4.85 }), true);
  assert.equal(await resumed({ ...initial, side: 'Bottom', atBat: 63 }), true);
  assert.equal(await resumed({ ...initial, inning: 9, atBat: 70 }), true);
  assert.equal(await resumed({ ...initial, gamePk: 124 }), true);
  await createRallySender({ ...slack, channel: 'other' })(initial);
  assert.deepEqual(slack.messages.map(m => m.thread_ts),
    [undefined, '1', '1', undefined, undefined, undefined, undefined]);
  for (const m of slack.messages.filter(m => m.thread_ts)) assert.equal(m.reply_broadcast, false);
  assert.match(slack.messages[2].text, /3.35 → 4.85/);
  assert.equal(slack.messages[6].channel, 'other');
});

test('a missing saved Slack parent disables delivery instead of broadcasting replies', t => {
  const dir = mkdtempSync(join(tmpdir(), 'li-test-'));
  t.after(() => rmSync(dir, { recursive: true }));
  const path = join(dir, 'threads.json');
  writeFileSync(path, JSON.stringify([['scores:123:8:Top', { li: 2, atBat: 57, time: Date.now() }]]));
  assert.throws(() => createRallySender({ ...mockSlack(), path }), /Invalid saved rally thread/);
});

test('failed posts do not advance the threshold or cause channel fallback', async () => {
  const slack = mockSlack();
  let fail = true;
  const send = createRallySender({ ...slack, post: async p => {
    if (fail) throw new Error('Slack unavailable');
    return slack.post(p);
  } });
  await assert.rejects(send(initial), /unavailable/);
  fail = false;
  assert.deepEqual(await Promise.all([send(initial), send(initial)]), [true, false]);
  const next = { ...initial, atBat: 58, li: 4 };
  fail = true;
  await assert.rejects(send(next), /unavailable/);
  fail = false;
  assert.equal(await send(next), true);
  assert.equal(slack.messages[1].thread_ts, '1');
});

// Minimal MLB feed shape from MIL at COL, June 5, 2026. No Slack or network.
function snapshot(atBat, outs, home, bases) {
  const id = 100 + atBat;
  const status = { abstractGameState: 'Live', detailedState: 'In Progress' };
  const offense = { batter: { id } };
  ['first', 'second', 'third'].forEach((base, i) => {
    if (bases & (1 << i)) offense[base] = { id: 10 + i };
  });
  const linescore = {
    currentInning: 9, inningHalf: 'Bottom', inningState: 'Bottom', outs, offense,
    teams: { away: { runs: 5 }, home: { runs: home } },
  };
  const game = { gamePk: 824350, gameType: 'R', status, linescore,
    teams: { away: { team: { abbreviation: 'MIL' } }, home: { team: { abbreviation: 'COL' } } } };
  const feed = { gamePk: game.gamePk, gameData: { status }, metaData: { timeStamp: '20260606_032109' },
    liveData: { linescore, plays: { currentPlay: {
      about: { atBatIndex: atBat, isComplete: false, inning: 9, halfInning: 'bottom' },
      count: { outs }, matchup: { batter: { id, fullName: 'Hitter' }, pitcher: { fullName: 'Pitcher' } },
    } } } };
  return { game, feed };
}
const now = () => Date.parse('2026-06-06T03:21:11Z');

test('scoreless changes can trigger threaded alerts, even after midnight UTC', async () => {
  const slack = mockSlack();
  const send = createRallySender(slack);
  const states = [[71,0,3,0], [72,0,3,1], [73,0,3,3], [74,1,3,3],
    [75,1,3,7], [76,1,4,7], [77,2,5,5]];
  for (const args of states) {
    const { game, feed } = snapshot(...args);
    const request = async url => {
      if (url instanceof URL) {
        assert.equal(url.searchParams.get('startDate'), '2026-06-04');
        assert.equal(url.searchParams.get('endDate'), '2026-06-05');
        return { dates: [{ games: [game] }] };
      }
      assert.match(url, /824350\/feed\/live/);
      return feed;
    };
    const options = { request, now, zone: 'America/New_York' };
    await pollRallies(send, options);
    await pollRallies(send, options);
  }
  assert.deepEqual(slack.messages.map(m => m.thread_ts), [undefined, '1', '1', '1']);
  assert.match(slack.messages[0].text, /MIL 5 – COL 3/);
  assert.match(slack.messages[3].text, /6.85/);
});

test('only active regular-season games can trigger a live feed request', async () => {
  const { game } = snapshot(72, 0, 3, 1);
  const games = [{ ...game, gameType: 'P' }, { ...game, status: { abstractGameState: 'Final' } }];
  let requests = 0;
  const request = async () => {
    requests++;
    return { dates: [{ games }] };
  };
  assert.equal(await pollRallies(assert.fail, { request, now }), false);
  assert.equal(requests, 1);
});

test('skip stale, delayed, completed and inconsistent states', () => {
  const { game, feed } = snapshot(72, 0, 3, 1);
  assert.ok(liveCandidate(game, feed, now()));
  assert.equal(liveCandidate(game, feed, now() + 100000), null);
  for (const change of [
    f => { f.gameData.status.detailedState = 'Delayed'; },
    f => { f.liveData.plays.currentPlay.about.isComplete = true; },
    f => { f.liveData.plays.currentPlay.atBatIndex = 71; },
    f => { f.liveData.linescore.inningState = 'Middle'; },
    f => { f.liveData.linescore.offense.first.id = 172; },
    f => { f.liveData.linescore.offense.second = { id: 10 }; },
    f => { delete f.liveData.linescore.offense.first.id; },
    f => { delete f.liveData.linescore.teams.home.runs; },
    f => { f.liveData.plays.currentPlay.count.outs = 1; },
  ]) {
    const copy = structuredClone(feed);
    change(copy);
    assert.equal(liveCandidate(game, copy, now()), null);
  }
});

test('30-game replay routes 142 channel posts and 28 replies to the right roots', async () => {
  const rows = readFileSync(new URL('../analytics/june26_appearances.csv', import.meta.url), 'utf8');
  const slack = mockSlack();
  const send = createRallySender(slack);
  const roots = new Map();
  const games = new Set();
  const appearances = rows.trim().split('\n').slice(1);
  assert.equal(appearances.length, 2318);
  for (const line of appearances) {
    const [gamePk, atBat, , , inning, bottom, homeLead, outs, bases] = line.split(',').map(Number);
    games.add(gamePk);
    const li = alertLI({ inning, bottom, homeLead, outs, bases });
    const side = bottom ? 'Bottom' : 'Top';
    if (!await send({ ...initial, gamePk, atBat, inning, side, li, outs, bases })) continue;
    const key = [gamePk, inning, side].join('/');
    const payload = slack.messages.at(-1);
    if (roots.has(key)) {
      assert.equal(payload.thread_ts, roots.get(key));
      assert.equal(payload.reply_broadcast, false);
    } else {
      assert.equal(payload.thread_ts, undefined);
      roots.set(key, String(slack.messages.length));
    }
  }
  assert.equal(games.size, 30);
  assert.equal(roots.size, 142);
  assert.equal(slack.messages.length, 170);
});
