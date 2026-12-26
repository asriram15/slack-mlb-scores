# Slack MLB Live Scores

Slack bot that posts compact MLB score alerts to a channel when runs score or games end. Uses the free [MLB Stats API](https://statsapi.mlb.com) (no API key) and [Slack Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode) so you do not need a public HTTPS URL.

## Features

- **Live channel alerts** — posts when the score changes (batter, pitcher, who scored). Multiple runs in one poll interval each get their own post.
- **Optional high-leverage alerts** — posts a tune-in message during a live plate appearance and threads any escalations under it.
- **Morning schedule** — posts each game day's slate at 9:00 AM Eastern by default, including probable starters, playoff series status, and national TV channels.
- **National TV listings** — shows national broadcast channels in the morning schedule and `/scores` board when MLB provides them.
- **Finals** — one-line Final alert; walk-offs and game-ending outs when the feed provides them.
- **Postponements** — shows as Postponed (with reason) instead of a fake Final 0–0.
- **Hold scoring alerts until complete** — waits for an at-bat to finish before posting a score change (e.g. wild pitch during a walk).
- **Highlight clips** — when MLB publishes a clip for a scoring play, replies in that alert’s thread with the video URL.
- **Schedule-driven polling** — polls fast while games are scheduled or live, slower when the slate is idle.

Optional: a `/scores` slash command for today’s board (see below).

## Prerequisites

- Node.js 20+
- A Slack workspace (free plan is fine)
- A dedicated channel for score alerts

## Slack app setup

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → **From scratch**.
2. **Socket Mode** → Enable → create an **App-Level Token** with `connections:write` → copy as `SLACK_APP_TOKEN` (`xapp-...`).
3. **OAuth & Permissions** → **Bot Token Scopes**: `chat:write` (add `commands` only if you want `/scores`).
4. **Install to Workspace** → copy **Bot User OAuth Token** as `SLACK_BOT_TOKEN` (`xoxb-...`).
5. Create channel `#mlb-scores`, run `/invite @YourAppName`.
6. Open channel details → copy **Channel ID** → `SLACK_SCORES_CHANNEL_ID`.

### Optional: `/scores` slash command

If you want an on-demand scoreboard:

1. **Slash Commands** → add `/scores` (create this **after** Socket Mode is enabled so Slack does not require a Request URL).
2. Usage hint: `[team]` (e.g. `NYY`).
3. Ensure the bot has the `commands` OAuth scope and reinstall if you added it later.

```
/scores          # all games today
/scores NYY      # one team (3-letter abbrev)
/scores help     # abbreviation cheat sheet (ephemeral)
```

Athletics use `ATH` (alias `OAK`). Channel auto-updates always cover **all** MLB games; the team filter applies only to this command.

## Local setup

```bash
cd slack-mlb-scores
cp .env.example .env   # or create .env from the table below
# Edit .env with your tokens and channel ID
npm install
npm run test:mlb   # print today's board without Slack
npm start          # run bot (keep terminal open)
```

Invite the bot to your scores channel; alerts post there automatically while the process is running.

## Environment variables

| Variable | Required | Description |
|----------|----------|-------------|
| `SLACK_BOT_TOKEN` | Yes | Bot token (`xoxb-...`) |
| `SLACK_APP_TOKEN` | Yes | App-level token (`xapp-...`) with `connections:write` |
| `SLACK_SCORES_CHANNEL_ID` | Yes | Channel ID for change-triggered posts |
| `LI_ALERT_MODE` | No | `off` (default), `dry-run` to log simulated leverage alerts, or `live` to send them to the scores channel |
| `LI_STATE_FILE` | No | Live Slack thread timestamps and last alerted LI per half-inning (default `.li-threads.json`) |
| `POLL_INTERVAL_MS` | No | Active poll interval when any game is Preview/Live (default `120000` = 2 min). Use `60000` for faster play detail catch-up. |
| `POLL_IDLE_INTERVAL_MS` | No | Idle poll interval when the slate is all Final or empty (default `600000` = 10 min). Still checks the schedule so a new slate is noticed. |
| `LIVE_FEED_RETRIES` | No | Retries when loading play-by-play after a score change (default `4`) |
| `LIVE_FEED_RETRY_MS` | No | Delay between live feed retries in ms (default `800`) |
| `PLAY_DETAIL_MAX_RETRIES` | No | Poll cycles to backfill missing play details or incomplete at-bats (default `8`) |
| `VIDEO_HIGHLIGHT_MAX_WAIT_MS` | No | Wall-clock ms to wait for a highlight clip after the score alert (default `7200000` = 2 hours). Some clips lag 45–60+ minutes. |
| `VIDEO_HIGHLIGHT_MAX_RETRIES` | No | Legacy: if set (and `VIDEO_HIGHLIGHT_MAX_WAIT_MS` is not), wait ≈ retries × `POLL_INTERVAL_MS`. |
| `GAME_DAY_TZ` | No | Timezone for "today" / "yesterday" date boundaries (default `America/New_York`) |
| `DAILY_SCHEDULE_ENABLED` | No | Set to `false` to disable the daily schedule post (default `true`) |
| `DAILY_SCHEDULE_TIME` | No | Schedule post time in `HH:MM`, interpreted in `GAME_DAY_TZ` (default `09:00`) |
| `DAILY_SCHEDULE_STATE_FILE` | No | File used to prevent duplicate posts after a restart (default `.daily-schedule-state.json`) |


## High-leverage alerts

The first plate appearance with an estimated Leverage Index (LI) of at least **1.85** gets a channel post. A later plate appearance in the same half-inning gets a reply in that post’s thread when LI rises at least **1.50 points above the last successful alert**. The bot never broadcasts these replies to the channel. A drop in LI leaves the threshold unchanged. The other team starts a new thread when it qualifies.

For example, in the [June 5 Milwaukee–Colorado replay](docs/june26_holdout.md), the bottom of the ninth produced one channel post at 1.87 and three replies at 3.68, 5.18 and 6.85. The bot rounds LI for display only.

- Run `npm test` to replay 30 games offline with mock Slack. Set `LI_ALERT_MODE=dry-run` and restart to preview leverage alerts from live games. **Normal scores, highlights and schedule posts still go to Slack in dry-run mode.**
- For delivery, set `LI_ALERT_MODE=live` and restart. Run one watcher and keep `LI_STATE_FILE` on persistent storage to preserve threads across restarts. If the file is lost, a rally can get a second channel post.
- The watcher checks the regular-season slate every 15 seconds during games and every minute when idle. It verifies qualifying states against the live feed, even if the score has stayed the same. Short plate appearances or delayed data can cause missed alerts.
- After retraining the [Statcast model](docs/watchability.md), run `python3 -B analytics/export_alerts.py` and `python3 -B -m unittest discover -s analytics` to refresh and verify the lookup. The running bot only needs Node.

## Project layout

```
src/
  daily-schedule.js # Morning schedule timer and Slack post
  index.js       # Bolt app entry (+ optional /scores)
  mlb.js         # MLB Stats API client
  teams.js       # MLB team IDs + slash-command parsing
  format.js      # Slack message formatting
  state.js       # Change detection + pending queues
  poller.js      # Interval polling + channel posts
  rally-watcher.js # Independent regular-season polling for leverage alerts
  rallies.js     # Live state checks and Slack thread routing
  li-alerts.json # Generated lookup of qualifying game states
  plays.js       # Live feed scoring play parsing
  highlights.js  # Highlight clip lookup by playId
```

## Limitations

- MLB Stats API is unofficial and may change without notice.
- In-memory state resets on restart; the bot will not re-post current scores until the next change.
- Highlight clips often lag the live feed by a few minutes (sometimes 45–60+); the bot retries in-thread until the clip appears or the wait expires. MLB does not publish a clip for every scoring play (e.g. many fielding errors).
- Final alerts include the **last scoring play** (walk-off) or the **game-ending out** (groundout, strikeout, etc.) when the game ends without a run on that play.
