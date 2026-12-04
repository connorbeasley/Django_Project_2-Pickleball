# 22 - My games and the remaining fixes

## Goal
Give players one page with all their games, keep the division page fresh, and fix the small problems left on the test plan.

Covers test plan items P1 to P6, K6, I9, I12, L9, H8, H14, N5, E7, and decisions Q4, Q10, Q15, Q17, Q25b.

## 1. My games (`my-games/`, `my_games`), login required
- Finds every team the user is captain or partner of (doubles), and every scramble player entry they're captain of. Then it collects all their games, doubles and scramble.
- Each game shows: the date, time and court (or "Time not set"), the tournament and division (linked to the division page), the matchup with scores, and an "Enter score" link when `can_enter_score` / `can_enter_scramble_score` allows it.
- Two sections: **Upcoming** (no score yet), soonest first, then **Played** (scored), most recent first.
- No teams: "You're not on any teams yet." with a link to the Tournaments page.
- The navbar gets a "My games" link for logged-in users.

The game list goes in a helper, `games_for_user(user)` in `helpers.py`. It returns `(upcoming, played)`, two lists of games with `game.kind` set to "doubles" or "scramble" so the template knows which links to build.

## 2. The division page reloads once an hour
`base.html` gets an empty `{% block head_extra %}` in `<head>`. The division page fills it with `<meta http-equiv="refresh" content="3600">`. No JavaScript.

## 3. Confirm before rebuilding a schedule
- When a division already has games, "Rebuild schedule" becomes a link to the `generate_schedule` URL. A GET there shows a confirm page: "Rebuild the schedule? This deletes all N games and their times and courts, then builds a new schedule." It has a "Rebuild schedule" POST button and Cancel.
- "Build schedule" (no games yet) stays a one-click POST button.
- A GET when there are no games still just redirects back.

## 4. Games per team, shown before building
In the admin tools, for a doubles division with at least 2 active teams and a valid games per night, a note says something like: "Building makes 6 games a night (18 in all). Each team plays 2 games a night. A full round robin is 15 games a night."
- When the counts differ: "Teams play 1 to 3 games a night."
- `games_per_team(teams, num_weeks, games_per_week)` in `helpers.py` runs `build_schedule` in memory (nothing saved) and returns the fewest and most games any team plays in a night. That's the real answer, which isn't always games ÷ teams.
- When games per night is too high, the note says the most allowed (the same rule the build uses).

## 5. Editing a forfeit's score makes it a real game
In `enter_score`, saving a score sets `game.forfeit = False`. (Only admins can edit a forfeit, since players can't change a score once entered.)

## 6. No duplicate team names in a division
In `new_team`, if the division already has a team with that name (ignoring capitals), the form error is "A team with that name already exists in this division." For scramble: "A player with that name is already signed up."

## 7. Dropping a team before the schedule exists removes it
In `drop_team`, if the division has no games yet, the confirm page says "There's no schedule yet, so <team> will be removed and the spot opens up." The POST deletes the team, with the message "<team> removed." Otherwise it works the same as now.

## 8. Any admin can raise a full division's max teams
- `edit_max_teams`: allowed for any tournament admin (`is_admin`), not only the superuser.
- `edit_max_teams`: refused once scores are entered ("Scores have been entered, so no more teams can be added."), which sends them back to the division page.
- `new_team`: when the division is full, admins (not only the superuser) are sent to the raise-max page.

## 9. Adding someone who's already an admin
`add_admin`: if the user is already an admin, the form error is "<name> is already an admin." Nothing changes.

## Tests
- My games:
  - a player on teams in two tournaments sees all their games, upcoming before played
  - scramble games show up
  - an "Enter score" link appears when allowed
  - the empty message
  - logged out goes to login
- The division page has the refresh tag, and the home page doesn't.
- Rebuild:
  - a GET with games shows the confirm page and changes nothing
  - a POST rebuilds
  - a GET with no games redirects
- `games_per_team`:
  - 4 teams, 2 a night: each team plays 1
  - 4 teams, 3 a night: 1 to 2
  - the note shows on the division page for admins
- Forfeit edit: an admin saves a new score on a forfeit game, and `forfeit` becomes False.
- Duplicate names: refused in doubles and scramble, ignoring capitals. A different name works.
- Early drop:
  - with no games, the POST deletes the team
  - with games, it drops and forfeits as before
- Max teams:
  - a co-admin (not superuser) can raise it
  - a non-admin gets 404
  - refused after scores
  - a full division sends an admin to the raise page
- Add admin twice: the error, and still one admin row.

## Acceptance tests
- Log in as `player1`, open My games: the Tuesday League and Friday Scramble games, all under Played (the demo is finished).
- A division page's source has the refresh tag.
- As director, click "Rebuild schedule" on a built division: a confirm page. Cancel returns with nothing changed.
- On a new division with 6 teams and 6 games, the admin tools say each team plays 2 games a night and a full round robin is 15.
- Add a team named "net ninjas" to Beginner mixed in a copy of the Shootout: refused.
- As `coadmin`, raise a full division's max teams in a test tournament where they're an admin.
