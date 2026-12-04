# 18 - Standings that rank correctly and explain themselves

## Goal
Rank teams the way the director (and players) expect, show the order on the page, and make forfeits and dropped teams fair. Today the wins mode sorts by the number of wins, so a 2-2 team can rank above a 2-1 team, forfeits add 11 free points, and dropped teams mix in with active ones.

Covers test plan items M1 to M9, M10 (W% column), K4, and the demo data ties.

## The order (assumption 14)
- **Wins and losses** mode: 1. win % (wins ÷ games played, 0 games = 0), 2. points scored, 3. point differential (+/-), 4. name (A to Z).
- **Total points** mode: 1. points scored, 2. +/-, 3. win %, 4. name.
- In both modes, dropped teams are always below every active team (sorted among themselves the same way).

## Forfeits
A forfeit still counts as a game played, a win for the opponent, and a loss for the dropped team. It adds nothing to Points, points allowed, or +/-. (The board still shows the 11 - 0 score with the "forfeit" tag.)

## helpers.py
- `win_pct(row)`: wins ÷ played, or 0 when played is 0.
- `rank_rows(rows, ranking_method)`: fills in `diff`, `pct`, and `pct_display` (like ".667", "1.000", ".000") on each row, then returns the rows sorted by the order above. One sort key per mode, with `team.dropped` first so dropped teams go last. Used by both `standings` and `scramble_standings`, which replaces their two copies of the sorting code.
- `standings(division)`: skip points and allowed for forfeit games (still count played, wins, losses).
- `scramble_standings`: unchanged apart from calling `rank_rows` (scramble has no forfeits).

## Division page (standings section)
- Above the table, a short "How teams are ranked" note with numbered steps that match the mode:
  - Wins mode: "1. Wins and losses (win %)  2. Points scored  3. Point differential (+/-)"
  - Points mode: "1. Points scored  2. Point differential (+/-)  3. Wins and losses (win %)"
  - Then one line: "Forfeits count as a win or loss but add no points. Dropped teams are listed last." (Doubles only. Scramble has no forfeits or drops, so it just shows the steps.)
- New **W%** column after L, showing `pct_display`.

## Demo data
Each finished division gets a pair of teams with the same record **and** the same points, where +/- decides:
- Tuesday League: week 3 Drop Shot Divas beat Dink Dynasty 11 - 5 (was 11 - 9). Both are 5-1 with 51 points; Dink Dynasty +14, Drop Shot Divas +12.
- Saturday Shootout, Beginner mixed: Paddle Pals lose to Third Shot 8 - 11 (was 7). Net Ninjas and Paddle Pals: 4-1, 52 points, +21 vs +7.
- Saturday Shootout, Intermediate women's: Lob Queens lose to Spin Sisters 6 - 11 (was 4). Both 3-1, 39 points, Lob Queens +11, Spin Sisters +8.
- Saturday Shootout, Advanced men's: Big Dinkers lose to Kitchen Crashers 9 - 11 (was 8). Both 2-1, 31 points, Big Dinkers +9, Kitchen Crashers +8.
- Friday Scramble: round 7, Cara and Dev lose 6 - 11 (was 3). Amy and Dev: 1-6, 53 points, Dev -20, Amy -23.

The README's tie table is updated to match.

## Tests
- `rank_rows`, wins mode: 2-1 above 2-2; 0-3 above 0-4 (same 0%, then points); same record and points, better +/- first; everything equal, A before B by name.
- `rank_rows`, points mode: more points first, even with fewer wins.
- A dropped team with the best record is listed last.
- No games: every row 0%, sorted by name, no crash.
- Forfeits: after dropping a team, the opponent gets the win but no points or +/- from that game.
- The division page shows "How teams are ranked" with the steps in the right order for each mode, and a W% column.

## Acceptance tests
- Tuesday League: Dink Dynasty and Drop Shot Divas both 5-1 with 51 points; Dink Dynasty is seed 1 on +/-. Lob Stars (dropped) is last. Forfeits added no points.
- Each Saturday Shootout division and the Friday Scramble show a same-record, same-points pair split by +/-.
- The note above each standings table lists the steps in order.
- Switch the Tuesday League to "Total points" in /admin: the note changes and the order follows points.
