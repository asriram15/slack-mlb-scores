import { todayInTimezone, yesterdayInTimezone } from './mlb.js';
import { createRallySender, inProgress, liveCandidate, situation } from './rallies.js';

const FIELDS = 'gamePk,status,abstractGameState,detailedState,linescore,currentInning,inningHalf,inningState,outs,teams,away,home,runs,offense,first,second,third,batter,id';
const SCHEDULE_FIELDS = 'dates,games,gameType,team,abbreviation,' + FIELDS;
const PLAY_FIELDS = 'metaData,timeStamp,gameData,liveData,plays,currentPlay,about,atBatIndex,isComplete,inning,halfInning,count,matchup,pitcher,fullName,' + FIELDS;

async function getData(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(6000) });
  if (!response.ok) throw new Error(`MLB HTTP ${response.status}`);
  return response.json();
}

// The score poller deliberately waits for completed plays. Keep its cursor and timer independent.
export async function pollRallies(send, {
  request = getData, now = Date.now, zone = process.env.GAME_DAY_TZ ?? 'America/New_York',
} = {}) {
  const date = new Date(now());
  const url = new URL('https://statsapi.mlb.com/api/v1/schedule');
  url.search = new URLSearchParams({
    sportId: '1', startDate: yesterdayInTimezone(zone, date), endDate: todayInTimezone(zone, date),
    hydrate: 'linescore,team', fields: SCHEDULE_FIELDS,
  });
  const slate = await request(url);
  const games = slate.dates.flatMap(d => d.games).filter(g => g.gameType === 'R' && inProgress(g.status));
  const candidates = games.filter(g => situation(g.linescore));
  // Fetch only the current play for qualifying games. Never send on schedule data alone.
  for (let i = 0; i < candidates.length; i += 3) {
    await Promise.all(candidates.slice(i, i + 3).map(async game => {
      try {
        const feed = await request(`https://statsapi.mlb.com/api/v1.1/game/${game.gamePk}/feed/live?fields=${PLAY_FIELDS}`);
        const state = liveCandidate(game, feed, now());
        if (state) await send(state);
      } catch (err) {
        console.error(`[rallies] game ${game.gamePk}:`, err.message);
      }
    }));
  }
  return games.length > 0;
}

export function startRallyWatcher(app, channel) {
  const mode = process.env.LI_ALERT_MODE ?? 'off';
  if (mode === 'off') return;
  if (!['live', 'dry-run'].includes(mode)) {
    console.error('[rallies] LI_ALERT_MODE must be off, dry-run or live');
    return;
  }
  let send;
  let simulatedId = 0;
  try {
    send = createRallySender(mode === 'live' ? {
      channel, post: payload => app.client.chat.postMessage(payload),
      path: process.env.LI_STATE_FILE || '.li-threads.json',
    } : {
      channel, post: async payload => {
        const ts = 'simulated-' + ++simulatedId;
        console.log('[rallies] dry-run', { ts, ...payload });
        return { ok: true, ts };
      },
    });
  } catch (err) {
    console.error('[rallies] cannot load saved threads, watcher disabled:', err.message);
    return;
  }

  let delay = 15000;
  async function tick() {
    try {
      delay = await pollRallies(send) ? 15000 : 60000;
    } catch (err) {
      delay = Math.min(delay * 2, 120000);
      console.error('[rallies] schedule failed:', err.message);
    }
    setTimeout(tick, delay);
  }
  void tick();
}
