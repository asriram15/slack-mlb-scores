# Does an alert at 1.85 catch the big moments?

**Keep 1.85 for a silent live trial.** The Statcast model identified 274 of 275 high-leverage plate appearances and flagged 70 others. Of those 70, 59 had a FanGraphs LI of at least 1.80. The trial should measure whether a fan would still have time to switch games.

![Estimated versus FanGraphs leverage and the only missed plate appearance](june26_leverage.svg)

## Comparison

Both models were frozen at commit `be483ad`. Decisions use unrounded estimates ≥ 1.85 against [FanGraphs' definition of high leverage](https://library.fangraphs.com/misc/li/) of LI ≥ 2.00. We count one candidate per completed plate appearance before any alert grouping, delivery delays or cooldowns.

| Model | Caught | Missed | Extra flags | Recall | Precision | Mean absolute LI error | Error for LI ≥ 2 | RMSE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Statcast transitions | 274 | 1 | 70 | 99.6% | 79.7% | 0.0486 | 0.137 | 0.108 |
| Original assumptions | 266 | 9 | 54 | 96.7% | 83.1% | 0.0999 | 0.257 | 0.154 |

Mean absolute error fell 51% overall and improved in each of the [30 games](june26_results.csv). The fitted model averaged 0.032 above the reference. Its highest-leverage example was [Brewers at Rockies, play 82](https://www.fangraphs.com/scores/play-log?date=2026-06-05&hometeamid=19&dh=0), with the bases loaded, one out and Colorado down one in the ninth. FanGraphs reported 8.31 and the model estimated 8.23.

| Window | Appearances | Caught / high | Extra flags | Mean absolute LI error |
| --- | ---: | ---: | ---: | ---: |
| Innings 1–6 | 1,508 | 92 / 92 | 51 | 0.037 |
| Innings 7–9 | 747 | 143 / 143 | 15 | 0.047 |
| Extra innings, top | 35 | 19 / 19 | 4 | 0.485 |
| Extra innings, bottom | 28 | 20 / 21 | 0 | 0.162 |

## Extra innings review

Five games reached extras. The [MLB automatic runner rule](https://www.mlb.com/glossary/rules/designated-runner) applies at the start of every regular-season extra half-inning. All 14 opening states matched that rule. Use the actual occupied bases for the current batter. An opening snapshot missing the runner warrants a refresh. A later empty base is valid.

The miss occurred in [Milwaukee at the Athletics, play 103](https://www.fangraphs.com/scores/play-log?date=2026-06-08&hometeamid=10&dh=0). With two outs and nobody on in the bottom of the tenth, the home team trailed by one. FanGraphs reported 2.03 and the estimate was 1.8351. That fell 0.0149 short of the alert cutoff.

The larger numerical discrepancy was in top halves. The model estimated 3.09 for each tied opening state, while FanGraphs ranged from 2.48 to 2.72. An exploratory replay kept the actual bases but used the top-of-ninth calculation for how the game would continue, which starts the next half empty. Top-half error fell from 0.485 to 0.148. This is a sensitivity check on five games. FanGraphs' internal convention remains unverified. Keep the rule-aware model and compare both approaches on fresh extra-inning games, scoring agreement with LI separately from win-probability calibration against actual outcomes.

## Polling review

A seventh-inning minimum would discard 92 high-leverage moments. Combining it with a one-run maximum gap would discard 131 of 275 before scoring. The existing score loop in [poller.js](../src/poller.js) waits for pending video work, skips unchanged scores and holds unfinished scoring plays. The proposed changes below supersede the early late-game filter for a future trial.

1. Keep that loop intact. Start a separate opt-in watcher in [index.js](../src/index.js). Trial lightweight, batched linescores across all live regular-season games every 10–15 seconds. Check API load, avoid overlapping polls and back off on errors.
2. Include runner occupancy and distinguish a missing score from zero. Export a versioned lookup from the fitted Python model to the Node runtime under `src/`. Test parity across reachable states, including the threshold boundary. Use half-inning, home score minus away score, outs and base bits 1/2/4. Reuse inning 10 for later regular-season extras.
3. Confirm candidates with [fetchLiveFeed](../src/mlb.js). Refresh stale or conflicting snapshots and only consider active, unfinished plate appearances. Recompute after runner movement. Track milestones separately.
4. Start with logging only. Record first detection, time remaining, duplicates, missing states, request counts and missed opportunities. Group repeated observations by channel, game and at-bat. Persist delivered keys only after success and recheck liveness before retry. Compare cooldowns in replay before enabling any suppression.

The 344 candidates averaged 11.5 per game, including 29 in one game. Several consecutive batters can represent a single opportunity to switch games. Report coverage of both plate appearances and distinct rallies before choosing a notification policy.

## Sample and reproducibility

We selected each team's first completed regular-season home game on or after June 1, 2026, using the [MLB schedule](https://statsapi.mlb.com/api/v1/schedule?sportId=1&gameType=R&startDate=2026-06-01&endDate=2026-06-09). The sample ends June 9, after the 2023–25 training window. It covers all 30 home teams but only nine calendar days. Games and consecutive batters share conditions, so the pooled recall is descriptive.

The [manifest](../analytics/june26_games.csv) links the 30 FanGraphs logs and records MLB box-score totals. We confirmed both teams, date, final score, sequential play numbers, duplicate-table agreement and terminal win expectancy. The 2,413 plays included 95 separate runner events. For each completed appearance, we kept the earliest logged state, including preceding runner events in the same half. An inning-ending runner out does not create an extra appearance. Both sides matched MLB's plate-appearance counts in all games. A check of the scoring utility found that it skipped numeric zero for error metrics. The fix includes the zero in all 2,318 comparisons.

The [data](../analytics/june26_appearances.csv) store first and final FanGraphs play numbers, game-wide appearance index, bottom-half indicator, home lead, outs, base occupancy and displayed LI. The estimator receives only the five state inputs. The original and fitted algorithms are unchanged. From the repository root run

```sh
python3 -B analytics/holdout.py
python3 -B analytics/holdout_report.py
python3 -B -m unittest discover -s analytics
npm test
```

## One alert per rally, with follow-ups

For the [per-game simulation](june26_notifications.csv), define one rally as one team's turn at bat in a half-inning. Alert at the first estimated LI ≥ 1.85. Subsequent appearances qualify only after leverage rises by the specified number of points above the last notification. A temporary drop does not reset the rule. Reset when the batting side changes. Only leverage alerts are included.

| Follow-up rule | Total | Follow-ups | Per game | Busiest game |
| --- | ---: | ---: | ---: | ---: |
| Every qualifying appearance | 344 | 202 | 11.47 | 29 |
| No follow-ups | 142 | 0 | 4.73 | 10 |
| +1.0 | 195 | 53 | 6.50 | 14 |
| +1.5 | 170 | 28 | 5.67 | 12 |
| +2.0 | 155 | 13 | 5.17 | 10 |

All grouped policies alerted by the first FanGraphs LI ≥ 2 appearance in 117 of 118 qualifying half-innings. This includes earlier heads-ups. At +1.5, 109 of 118 also had an alert directly on a high-leverage appearance. Grouping changed how often the bot followed up. For example, in the bottom of the ninth at Colorado on June 5, the +1.5 policy would have generated four alerts at approximately 1.87, 3.68, 5.18 and 6.85. Thresholds use full precision.

The [opt-in watcher](../README.md#high-leverage-alerts) uses the +1.5 rule. A replay with mock Slack produced 142 channel posts and 28 replies under the corresponding half-inning’s first post. These are offline first-state estimates. Actual delivery depends on polling and mid-appearance changes. Run `python3 -B analytics/rallies.py` to refresh the table and `npm test` to verify routing.
