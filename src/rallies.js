import { readFileSync, renameSync, writeFileSync } from 'node:fs';

const model = JSON.parse(readFileSync(new URL('./li-alerts.json', import.meta.url), 'utf8'));
const INCREASE = 1.5;
const MAX_AGE_MS = 90_000;
const RUNNERS = ['first', 'second', 'third'];

// Only qualifying states are exported. Keep full precision for escalation decisions.
export function alertLI({ inning, bottom, homeLead, outs, bases }) {
  const half = 2 * (Math.min(10, inning) - 1) + Number(bottom);
  return model.values[[half, homeLead, outs, bases].join(',')] ?? null;
}

export function situation(line) {
  const inning = line?.currentInning;
  const side = line?.inningState;
  const away = line?.teams?.away?.runs;
  const home = line?.teams?.home?.runs;
  if (!['Top', 'Bottom'].includes(side) || side !== line.inningHalf ||
      !Number.isInteger(inning) || inning < 1 || ![0, 1, 2].includes(line.outs) ||
      ![away, home].every(n => Number.isInteger(n) && n >= 0) || !line.offense) return null;

  let bases = 0;
  const seen = new Set();
  for (const [i, key] of RUNNERS.entries()) {
    const runner = line.offense[key];
    if (runner == null) continue;
    if (!runner.id || seen.has(runner.id)) return null;
    seen.add(runner.id);
    bases |= 1 << i;
  }
  const bottom = side === 'Bottom';
  const li = alertLI({ inning, bottom, homeLead: home - away, outs: line.outs, bases });
  if (li === null) return null;
  return { inning, side, away, home, outs: line.outs, bases, li };
}

export function inProgress(status) {
  return status?.abstractGameState === 'Live' && status.detailedState === 'In Progress';
}

// Re-evaluate on one consistent, fresh live-feed snapshot before posting.
export function liveCandidate(game, feed, now = Date.now()) {
  if (feed?.gamePk !== game.gamePk || !inProgress(feed.gameData?.status)) return null;
  const stamp = feed.metaData?.timeStamp;
  if (typeof stamp !== 'string') return null;
  const updated = Date.parse(stamp.replace(
    /^(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)$/, '$1-$2-$3T$4:$5:$6Z',
  ));
  if (!Number.isFinite(updated) || now - updated > MAX_AGE_MS || updated > now + 5000) return null;

  const line = feed.liveData?.linescore;
  const state = situation(line);
  const play = feed.liveData?.plays?.currentPlay;
  const about = play?.about;
  const batter = play?.matchup?.batter;
  const atBat = play?.atBatIndex ?? about?.atBatIndex;
  if (!state || about?.isComplete !== false || !Number.isInteger(atBat) || atBat < 0 ||
      (about.atBatIndex != null && about.atBatIndex !== atBat) ||
      about.inning !== state.inning || about.halfInning !== state.side.toLowerCase() ||
      play.count?.outs !== state.outs || !batter?.id || line.offense.batter?.id !== batter.id ||
      RUNNERS.some(base => line.offense[base]?.id === batter.id)) return null;

  return { ...state, gamePk: game.gamePk, atBat, batter: batter.fullName,
    pitcher: play.matchup.pitcher?.fullName, awayTeam: game.teams.away.team.abbreviation,
    homeTeam: game.teams.home.team.abbreviation };
}

function message(state, previous) {
  const { side, inning, awayTeam, away, homeTeam, home, outs, bases, li, batter, pitcher } = state;
  const runners = ['bases empty', '1st', '2nd', '1st & 2nd', '3rd', 'corners', '2nd & 3rd', 'bases loaded'];
  const headline = previous
    ? `*Leverage rising* · LI ${previous.li.toFixed(2)} → ${li.toFixed(2)}`
    : `*Tune in* · LI ${li.toFixed(2)}`;
  const matchup = [batter, pitcher].filter(Boolean).join(' vs. ');
  return [`${headline} · ${awayTeam} ${away} – ${homeTeam} ${home}`,
    [`${side} ${inning}`, `${outs} out${outs === 1 ? '' : 's'}`, runners[bases], matchup]
      .filter(Boolean).join(' · ')].join('\n');
}

function loadThreads(path) {
  if (!path) return new Map();
  try {
    const entries = JSON.parse(readFileSync(path, 'utf8'));
    if (!Array.isArray(entries)) throw new Error('Invalid rally state file');
    const threads = new Map(entries);
    // A missing thread_ts would silently turn an escalation into a channel post.
    for (const [key, entry] of threads) {
      if (typeof key !== 'string' || typeof entry?.parent !== 'string' || !entry.parent.trim() ||
          !Number.isFinite(entry.li) || !Number.isInteger(entry.atBat) || !Number.isFinite(entry.time)) {
        throw new Error('Invalid saved rally thread');
      }
    }
    return threads;
  } catch (err) {
    if (err.code === 'ENOENT') return new Map();
    throw err;
  }
}

// One writer per bot. Store the parent timestamp even after posting later replies.
export function createRallySender({ post, channel, path }) {
  const threads = loadThreads(path);
  const pending = new Set();
  return async function send(state) {
    if (!state || !(state.li >= model.cutoff)) return false;
    const key = [channel, state.gamePk, state.inning, state.side].join(':');
    const last = threads.get(key);
    if (pending.has(key) || (last && (state.atBat <= last.atBat || state.li < last.li + INCREASE))) {
      return false;
    }
    pending.add(key);
    try {
      const result = await post({
        channel, text: message(state, last), unfurl_links: false,
        ...(last ? { thread_ts: last.parent, reply_broadcast: false } : {}),
      });
      if (!result?.ok || typeof result.ts !== 'string' || !result.ts.trim()) {
        throw new Error('Slack did not confirm the rally message');
      }
      const now = Date.now();
      threads.set(key, { parent: last?.parent ?? result.ts, li: state.li, atBat: state.atBat, time: now });
      for (const [id, entry] of threads) {
        if (now - entry.time > 7 * 86400_000) threads.delete(id);
      }
      if (path) {
        writeFileSync(path + '.tmp', JSON.stringify([...threads]), { mode: 0o600 });
        renameSync(path + '.tmp', path);
      }
      return true;
    } finally {
      pending.delete(key);
    }
  };
}
