# MLB Watchability | Product brief

**First release goal** — Help a fan switch games while a decisive plate appearance is still underway. Anika owns the alert threshold, tolerance for interruptions and release decision. This branch starts with an offline prototype.

> Tune in · CHC at MIL · Bottom 9 · 3–3 · One out · Winning run on third

## Decision rules

Start with a transparent proxy. In the seventh or later, flag a tie or a one-run batting deficit when a runner on second or third could tie the game or put the batting team ahead. Include extra innings. Reevaluate after steals even when the score stays unchanged. This intentionally misses other big spots, including a potential walk-off homer with empty bases. Compare those misses against alert volume before expanding.

Keep urgency separate from preference. When several games qualify, highlight postseason elimination games first, then the stronger current pitcher and teams. Use standings and series state for playoff context, season winning percentage for team quality and cached pitcher whiff rate with sample size for pitching. Show the reason. Missing preferences must never suppress a qualifying alert. Never credit a starter who has left the game.

[Statcast pitch history](https://baseballsavant.mlb.com/csv-docs) can supply pitch type, speed and swing outcomes. Aggregate swings and misses per swing before game day. Compare against a simple strikeout-rate baseline. For a later calibrated [Leverage Index](https://library.fangraphs.com/misc/li/), estimate expected absolute win probability change by pre-play state relative to the average. Avoid using the actual outcome to trigger an alert. Live third-party latency remains unverified.

## Issues and ownership

| ID | Agent | Deliverable and acceptance |
| --- | --- | --- |
| W1 | Rules | Offline evaluator and boundary tests. Show a qualifying tie, a comeback threat and suppressed cases. |
| W2 | Feed | After W1, adapt fetchLiveFeed in src/mlb.js. Validate inning half, live status, outs, occupied bases, matchup and freshness against recorded snapshots. Reject incomplete or conflicting data. |
| W3 | Integration | After W2, dry-run an independent watcher. Refresh late-game candidates every 30 seconds and sample close games every 10–15 seconds as an experiment. Bound concurrency, time out and back off on errors. Log simulated alerts only. |
| W4 | QA | Replay changing counts, steals, game delays, duplicate polls, restarts and failed posts with mock Slack. Verify zero changes to scores, finals and highlights. |
| W5 | Analytics | Compare ranked alternatives using as-of standings and pitcher snapshots. Review sample recommendations with the owner and record preference changes. |
| W6 | Delivery | After W3–4 review, add opt-in Slack delivery, one successful post per channel, game and at-bat index. Persist sent keys across restarts. Retry only while still current. Start with a ten-minute per-game cooldown. |

## Review and rollout

The feed agent identified the 120-second default and the wait for completion in the scoring path. QA identified unchanged scores and restart duplicates. Keep watch state independent of the scoring cursor. Have each agent submit fixtures and limitations in a small PR referencing its issue. A second reviewer checks a missed opportunity and a false alarm. Record the owner's decision and corrections in the PR.

Measure the fraction of simulated posts with at least 15 seconds before the recorded end, missed eligible appearances, duplicates, requests per game and daily alert count. Proposed pilot gate is 80% timely across 30 qualifying alerts and zero duplicates. Report feed lag separately. Validate real delivery delay in a private pilot before broader rollout. Disable the watcher to roll back. Main pushes trigger deployment.

## Draft PR · Start live tune-in detection

Includes the brief and W1 only. Run npm test. No live polling changes, new credentials or Slack messages. Review whether the initial rule is too selective for the ninth inning.

## W7 · Independent performance alerts

Proposed defaults for the active matchup only. An individual pitcher with zero hits allowed and 18+ outs qualifies, as does one with 14+ strikeouts. For the current hitter, require three distinct cycle components and name the missing one. Use current-game box scores and completed hit events only. A hitless relief stint is distinct from a team no-hitter. Suppress duplicate milestone keys per game and channel, merge simultaneous reasons and let a new milestone bypass the ordinary leverage cooldown. Verify against official play logs separately from leverage. Offline detection exists, live integration remains open.

## W8 · Benchmark first

1. Pilot five full games selected before checking results. Verify that a permitted source exposes pre-appearance LI and the exact state for each row. [FanGraphs](https://library.fangraphs.com/misc/li/) defines the reference convention. Historical bulk access remains unverified. If unavailable, hand-match a small documented sample and report that limitation.
2. For each plate appearance use the state before the first pitch, including ordinary early innings. Match game, half inning, batting order of appearance, batter, outs, runners and score. Record ambiguous or missing matches separately and report coverage. Evaluate mid-appearance changes separately. Never use realized win probability changes as labels.
3. Export matched rows with header `game,pa,reference_li,flag,estimated_li`. Use game-wide unique appearance IDs, 1 or 0 for the rule and a blank estimate until a numeric model exists. Run `python3 analytics/validate.py matched.csv`. Test with `python3 -B -m unittest discover -s analytics`.
4. Freeze rules before testing on later full games. Report counts, precision and recall at LI ≥ 2, and mean absolute error for numeric estimates. Inspect misses by inning, including empty bases and extras. Compare with a simpler baseline of all games within one run in the seventh or later. A binary alert cannot establish numerical agreement.
5. Separately simulate notification limits, then measure lead time in live silent mode. Ask the viewer whether each recommendation was worth switching for. Compare alternatives at equal alert volume. Keep established LI if available and timely unless another approach improves viewer ratings. Record independent performance alerts outside the LI denominator.

## W8 pilot | 2024 World Series

FanGraphs play logs for [Game 1](https://www.fangraphs.com/scores/play-log?date=2024-10-25&hometeamid=22&dh=0), [Game 2](https://www.fangraphs.com/scores/play-log?date=2024-10-26&hometeamid=22&dh=0), [Game 3](https://www.fangraphs.com/scores/play-log?date=2024-10-28&hometeamid=9&dh=0), [Game 4](https://www.fangraphs.com/scores/play-log?date=2024-10-29&hometeamid=9&dh=0) and [Game 5](https://www.fangraphs.com/scores/play-log?date=2024-10-30&hometeamid=9&dh=0).

| Game | Completed appearances | LI ≥ 2 | Flagged | False positives |
| --- | ---: | ---: | ---: | ---: |
| 1 | 83 | 25 | 10 | 0 |
| 2 | 67 | 4 | 0 | 0 |
| 3 | 75 | 0 | 0 | 0 |
| 4 | 76 | 7 | 0 | 0 |
| 5 | 89 | 22 | 8 | 0 |

Browser collection required checking that the last play loaded. Verified consecutive play numbers, collapsed duplicate tables, and grouped 407 unique plays into 390 completed appearances. For runner events use the first recorded state and LI in the same appearance. Exclude inning-ending caught stealings without a completed appearance. Score was home first. Deficit is fielding runs minus batting runs. The fixture keeps only inputs and the binary high-leverage label. No outcomes enter the detector.

Run from the repository root with Node and Python 3.

```sh
node analytics/replay.js analytics/ws2024.json > /tmp/ws2024-flags.csv
python3 analytics/validate.py /tmp/ws2024-flags.csv
```

The rule caught 18 of 58 high-leverage appearances. All 18 qualified. A broader baseline flagging any game within one run from the seventh onward caught 32 with 31 false positives. Of the 40 misses, 22 preceded the seventh. Allowing two-run deficits with runners on second and third caught two more in Game 2. This was proposed after seeing the misses. Test on separate regular-season games before changing the rule. This pilot measures classification only. It cannot verify live delivery speed, numeric LI accuracy or generalization.

## Numeric LI pilot | Cardinals at Dodgers, March 2024

Model frozen at ab07bb6 before inspecting this four-game series. Run `python3 -B analytics/benchmark.py` from the repository root with Python 3 and Node installed. The benchmark reuses the original JavaScript alert rule. The numeric model uses generic event probabilities, simplified advancement and a dynamic program for home-team win probability. It divides expected absolute change by the average from 5,000 seeded simulations (0.03431). Both teams have equal strength. Tied extra innings start with a runner on second. The event assumptions are illustrative and were not fitted to FanGraphs.

| FanGraphs play log | PA | Mean absolute LI error | Detected / high | False positives |
| --- | ---: | ---: | ---: | ---: |
| [March 28](https://www.fangraphs.com/scores/play-log?date=2024-03-28&hometeamid=22&dh=0) | 68 | 0.034 | 0 / 0 | 0 |
| [March 29](https://www.fangraphs.com/scores/play-log?date=2024-03-29&hometeamid=22&dh=0) | 68 | 0.038 | 0 / 0 | 0 |
| [March 30](https://www.fangraphs.com/scores/play-log?date=2024-03-30&hometeamid=22&dh=0) | 88 | 0.154 | 21 / 22 | 3 |
| [March 31](https://www.fangraphs.com/scores/play-log?date=2024-03-31&hometeamid=22&dh=0) | 75 | 0.091 | 10 / 10 | 0 |

Source for reference LI is FanGraphs (TangoTiger). Matched by home club and date. Verified play numbering, duplicate copies and final outs. Grouped four runner events with the following batter using the earliest state, leaving 299 appearances. In the CSV, home_lead is home runs scored minus visitor runs scored, bottom is 1 in the bottom half and bases is a bit mask (first 1, second 2, third 4). The evaluator uses reference LI only after estimating the state.

At LI ≥ 2, the numeric model found 31 of 32 with three false positives. The original rule found 12 with none. Mean absolute error was 0.085 overall and 0.253 among high-leverage appearances. RMSE was 0.160. The largest miss was 2.71 versus 1.32 in the top of the tenth on March 30. Check extra-inning conventions on new games before adjusting the model. This single series has only two games with high-leverage observations. Test across teams and dates before deploying. These are candidate appearances before cooldowns or latency.

## Recall-first decision

Prioritize catching high-leverage appearances. Count extra candidates as potential viewing opportunities and measure viewer feedback separately. Keep FanGraphs LI ≥ 2 as the reference. Trial an estimated LI ≥ 1.90 as the alert trigger. Evaluate all innings, including early threats, and measure missed alerts after cooldowns separately.

The [absolute differences method](https://tht.fangraphs.com/crucial-situations/) weights the absolute change in win probability for each possible outcome by its probability. Divide their sum by the average swing across appearances. Our model uses a simulated denominator of 0.034309. The [FanGraphs overview](https://library.fangraphs.com/misc/li/) describes the concept. Its exact implementation and tables have not been verified.

The threshold sweep in analytics/benchmark.py is exploratory. Lowering the threshold from 2 to 1.90 rescued one missed situation and added one extra candidate. At 1.80 there were three further extras. Freeze 1.90 for the next independent evaluation. These four games now serve as development data. No live settings changed.

## Statcast transition model

Two Codex agents built the downloader and empirical model. Direct access timed out, so the training run used the [Statcast archive by Jensen Holm](https://huggingface.co/datasets/Jensen-holm/statcast-era-pitches). Local raw files are excluded from Git. The model file contains aggregate counts for offline use.

| Season | Unique pitch keys | Games | Scheduled finals |
| --- | ---: | ---: | ---: |
| 2023 | 717,945 | 2,430 | 2,430 |
| 2024 | 709,510 | 2,429 | 2,429 |
| 2025 | 684,562 | 2,342 | 2,430 |

Checked game IDs against MLB schedule totals and checksums. Pitch keys combine game, at-bat number and pitch number. Kept the first record for repeated keys, including ten conflicting 2025 rows. Missing 2025 game 777861 on May 19 and 87 games September 23–28. Game coverage cannot establish pitch completeness.

Train on transitions between consecutive plate appearances, including runs and base advances. Exclude the four STL at LAD benchmark games and bottom halves from the ninth onward for transition estimation to avoid walk-off censoring. Retain observed state frequencies for normalization. Pool teams and years. This evaluates historical agreement with FanGraphs, including training games later than the benchmark dates. The four games are development data.

At 1.90 the fitted model caught 31 of 32 with 3 extras versus 32 with 4 extras for the original. MAE fell from 0.08464 to 0.06517. A post-hoc cutoff of 1.85 caught all 32 with 6 extras. Test that candidate on fresh games before deployment.

### Reproduce

From the repository root, use Python 3.13 with PyArrow 25 for archive conversion. Only conversion requires PyArrow. The training command uses validated supplemental files in place of mirror dates when available.

```sh
python3 analytics/import_archive.py ~/Downloads/statcast_era_pitches.parquet
python3 analytics/fill_gaps.py     # requires MLB and Savant connectivity
python3 analytics/empirical.py analytics/raw/mirror --output analytics/raw/refit.json
```

To evaluate the saved model without downloads, run from analytics/

```sh
python3 -B -c 'from empirical import load_model, benchmark; print(benchmark(load_model(), 1.85))'
```

## Independent 30-game trial

[June 2026 results and polling review](june26_holdout.md) — At 1.85 the fitted model caught 274 of 275 high-leverage appearances. For a silent pilot, evaluate all live regular-season games. The original seventh-inning and one-run restrictions together would have excluded 131 qualifying appearances.
