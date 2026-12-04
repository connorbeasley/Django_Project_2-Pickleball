# 16 - No double-booking (courts and players)

## Goal
A team (or scramble player, or a person signed up in two divisions) is never in two games at the same time, and two games never share a court at the same time, across **every division in the tournament**. Auto-fill, copy week 1, auto-assign courts, and the Edit pages all follow these rules. The court board only shows courts that have games.

This matters most for one-night events, where several divisions share the courts.

Covers test plan items J1 to J5, J9, J11 to J14, K1, and S2. Changes assumption 4 (already updated in CLAUDE.md).

## Words used below
- **Night**: one week of a tournament. A scramble is treated as week 1 for now (spec 19 lets the admin pick its week).
- **People in a game**: each team in it (two for doubles, four players for scramble), plus the user accounts on those teams (captain and partner). Counting accounts means a person on a mixed team and a women's team isn't booked in both at 6:00.
- **Booking**: a game that already has a court and a time: its start, its end (start + its division's game length), its court, and its people.
- Two bookings **overlap** when each starts before the other ends (back-to-back is fine), the same rule as `court_conflict` today.

## helpers.py
Small helpers, each with a one-line comment:
- `week_of(game)`: `game.week` for doubles, 1 for scramble.
- `people_in(game)`: a set like `{('team', 5), ('team', 8), ('user', 13)}`.
- `add_minutes(t, minutes)`: the "attach a date, add, take the time back" trick `auto_times` uses today, moved into one place.
- `night_bookings(tournament, week, skip_division=None)`: bookings for every game (doubles and scramble) on that night that has a court and a time, leaving out `skip_division`'s games (the division being re-placed).
- `slot_is_free(bookings, court, start, end, people)`: False if any overlapping booking uses the same court or shares a person. Pass `court=None` to check only people.
- `place_in_waves(games, bookings, first_time, minutes, num_courts)`: for each game in order, try wave 0, 1, 2... (`first_time + wave * minutes`) and courts 1 to `num_courts`. Take the first free one, and add it to `bookings`. A game must end by midnight. Games that can't are left without a court and time and returned, and auto-fill warns: "Times and courts filled in, but some games (N) didn't fit before midnight. Try an earlier start time."
- `place_in_slots(games, bookings, slots, minutes)`: like `place_in_waves`, but only the given `(start_time, court)` slots are allowed. Returns the games that didn't fit (their court and time are cleared). If any are left over, it tries again starting from the next game in the list (rotating the order), up to one try per game, and keeps the try that left the fewest. This is simple to explain, and it handles cases like the demo's week 2, where the first game blocks a better fit.
- `court_conflict(game, court, start_time)`: rewritten on top of `night_bookings`, so it also sees scramble games (and scramble edits see doubles games). Returns the clashing game or None.
- `people_conflict(game, start_time)`: another game on the same night, at an overlapping time, that shares a person with this game, or None.
- `scramble_court_conflict` is removed (replaced by `court_conflict`).
- `schedule_problem(game, court, start_time)`: the court-number, court-clash and people-clash checks in one place, used by both Edit pages.
- `games_by_night(division)` and `assign_courts(games, bookings, num_courts)`: small helpers that keep the views short.
- `court_for` is removed (nothing uses it anymore).
- `court_board`: the columns are only the courts that have at least one game on that board, in order, instead of every court 1 to `num_courts`.

## Views
### Auto-fill times (`auto_times`)
- Now works for scramble too (games in round order, then game number). The "Not used for scramble" message is removed. Doubles: each week separately, games in game-number order.
- For each night: `bookings = night_bookings(tournament, week, skip_division=division)`, then `place_in_waves(...)`, then save the games.
- No clash warning anymore, since clashes can't happen. Message: "Times and courts filled in."

### Copy week 1 (`copy_week_one`)
- Slots = week 1's `(start_time, court)` for games that have both, sorted by time then court. If there are none: error "Set week 1's times and courts first."
- For each later week: `place_in_slots(...)` with that night's bookings from other divisions. Save.
- Message: "Copied week 1's times and courts to every week." If games were left over: a warning "Copied week 1's times and courts. 2 games didn't fit without double-booking a team. They're under "Needs a court and time" in their week."

### Auto-assign courts (`auto_courts`)
- Keeps each game's time. For each night, games with a time (earliest first) get the lowest court that's free at that time (other divisions included). A game with no free court at its time loses its court. Games with no time are left alone.
- Message: "Courts assigned." Plus warnings when needed: "3 games need a time first." / "1 game has no free court at its time."

### Edit game / Edit scramble game
After the existing court-number check, also check:
1. `court_conflict` (now across both kinds of games). Same message as today.
2. `people_conflict` when a time is filled in: "Someone in this game is already playing at 6:00 PM (Week 2: Kitchen Crew vs Lob Stars)."

## Template
`division.html`: show the "Auto-fill times" link for scramble too. The court board needs no change (it already loops over `board.courts`).

## Data repair (demo league)
After the code works: in the local db, run copy week 1 on the Tuesday League (week 1 is already valid), check that no week double-books a team, then commit `db.sqlite3`. The scores stay. Only times and courts change.

## Tests
- `slot_is_free`: same court overlapping = busy, same team overlapping = busy, back-to-back = free, same account on two teams = busy.
- Auto-fill, for 2 to 8 teams, "once" and "twice", 1 and 4 weeks, with the most games per night allowed: every game gets a court and time, no person in two overlapping games, and no court used twice at once.
- Copy week 1 on the demo-style league (4 teams, 3 a night, week 1 at 6:00 court 1, 6:00 court 2, 6:30 court 3): every later week uses only those slots, nobody is double-booked, nothing is left over.
- Two divisions, one night, auto-filled at the same first time: no shared court at overlapping times. The second division uses the courts the first left open.
- A person who is captain of a team in two divisions is never in two games at once after auto-filling both.
- Scramble auto-fill: 8 players give 7 rounds on 2 courts with no player in two games at once. 20 players use at most 4 courts with no double-booking.
- Edit game: moving a game to a time when one of its teams is playing gives the error. A doubles game on a court and time a scramble game already uses gives the court error.
- Auto-assign courts on games that already have times: lowest free courts, none shared.
- `court_board` only lists courts that have games.

## Acceptance tests
- Demo league after the repair: weeks 1 to 4 each have 6:00 PM and 6:30 PM rows, and no team appears twice in a row.
- New one-night tournament, 4 courts, 30 minute games: Beginner mixed (6 teams, 6 games) and Intermediate women's (5 teams, 5 games). Auto-fill both at 9:00 AM. No team plays twice in one row, no court is used twice in one row, and the second division fills the open courts.
- Auto-fill on a scramble with 8 players: rounds at 30 minute steps, courts 1 and 2, and the board shows only courts 1 and 2.
- Edit a game into a time when one of its teams is playing: error.
- Every acceptance test from earlier specs still passes, except spec 06's two auto-fill layout examples and spec 13's "court 4 Open", which this spec replaces.
