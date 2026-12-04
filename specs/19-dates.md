# 19 - Dates

## Goal
Show real dates everywhere a week or night appears, sort the home page by date with a status label, let a scramble sit on any week of a league, and stop players from entering a score before the game's date. Times are Central time.

Covers test plan items C1, C2, E4, K2, L8, O5, and decisions Q3, Q5, Q7, Q16. Assumption 13 in CLAUDE.md.

## settings.py
`TIME_ZONE = 'America/Chicago'`. "Today" comes from `django.utils.timezone.localdate()`, so it's today in Waco, not in London.

## models.py
### Tournament: three small methods
- `week_date(self, week)`: `start_date + 7 days × (week - 1)`.
- `end_date(self)`: `self.week_date(self.num_weeks)`, the last night.
- `status(self, today=None)`: "Upcoming" before the start date, "Finished" after the end date, otherwise "In progress". `today` defaults to `localdate()` (the argument exists so tests can pick a day).

### Division: one new field
| Field | Type | Notes |
|---|---|---|
| `scramble_week` | PositiveIntegerField | default 1, `MinValueValidator(1)`. Which week a scramble is played on. Only used by scramble divisions. |

Add it to `specs/01-models.md`. `makemigrations`, then `migrate`. Existing divisions get 1.

### Game and ScrambleGame: `date(self)`
- `Game.date()`: `self.division.tournament.week_date(self.week)`.
- `ScrambleGame.date()`: `self.division.tournament.week_date(self.division.scramble_week)`.

So templates can show `{{ game.date|date:"D, M j" }}`.

## helpers.py
- `week_of(game)` for a scramble game returns `game.division.scramble_week` (was always 1). Everything in spec 16 that groups games by night now puts a scramble on its real week.
- `can_enter_score` and `can_enter_scramble_score`: for players (not admins), also return False when `localdate()` is before `game.date()`. The "Enter score" link is hidden, and the score URL gives 404, the same as any other score a player can't enter.
- `night_title(tournament, week)`: "Sat, Nov 21" for a one-night tournament, "Week 2 · Tue, Nov 10" otherwise.

## forms.py
`DivisionForm` gets `scramble_week`, labeled "Which week is the scramble on (scramble only)".

## Views
- `new_division`: after `form.is_valid()`, if the scramble week is more than the tournament's weeks, add the error "This tournament only has N weeks." to `scramble_week`. (The form can't check this itself, because the tournament isn't set on the division until `commit=False`.)
- `division`: board titles come from `night_title`. Doubles use each week, and scramble uses `scramble_week` (no more "Tonight").
- `index`: sort the tournaments into In progress (earliest start first), then Upcoming (soonest first), then Finished (most recent first). Pass the list in that order.

## Templates
- `index.html`: each fixture row shows the dates ("Nov 3 to Nov 24", or "Nov 21" for one night) and a status label. In progress gets a gold label, Upcoming a green outline, and Finished a muted one.
- `tournament.html`: the banner facts show "Nov 3 to Nov 24, 2026" (or the single date) and the status, in place of "Starts ...".
- `division.html`: the banner shows the scramble's date for scramble divisions.
- Score and edit pages (`enter_score`, `enter_scramble_score`, `edit_game`, `edit_scramble_game`): the heading line adds the date, like "Week 2, game 1 · Tue, Nov 10".

## Tests
- `week_date`: week 1 is the start date, and week 3 is 14 days later. `end_date` for 4 weeks is 21 days after the start.
- `status`: the day before the start is Upcoming, the start day and the last night are In progress, and the day after the end is Finished.
- Home page order: an in-progress, an upcoming, and a finished tournament come out in that order.
- Board titles: a 4-week league shows "Week 2 · " plus the date. A one-night event shows only the date. A scramble in week 3 shows week 3's date.
- `week_of` for a scramble game is its division's `scramble_week`.
- The division form refuses a scramble week past the tournament's weeks.
- Players: a game dated tomorrow can't be scored by a player (404 on the URL), a game dated today can, and an admin can score either.
- `TIME_ZONE` is `America/Chicago`.

## Acceptance tests
- Home page: Winter Classic (Upcoming) first, then the finished events, most recent first. Each shows its dates.
- Tuesday League: weeks are titled "Week 1 · Tue, Nov 3" through "Week 4 · Tue, Nov 24", on both tabs.
- Saturday Shootout boards are titled "Sat, Nov 21". Friday Scramble is titled "Fri, Nov 27", not "Tonight".
- Make a 4-week league with a scramble division on week 2: its board shows week 2's date.
- Turn on "players enter scores" for a test event dated in the future: a player sees no Enter score link. On the game's date they do.
