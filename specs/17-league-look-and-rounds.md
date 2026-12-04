# 17 - League look and the rounds view

## Goal
Make the site look like a real sports league's website: dark green and gold, bold condensed headings, scoreboard numbers, clean white cards. Still simple, still Bootstrap 4 plus one `<style>` block, still no JavaScript. Add a "Rounds" view of the schedule that looks like a March Madness bracket: one column per round, matchup cards with seed numbers, winner in bold. No lines between rounds, because in a round robin nobody advances.

This replaces the spec 13 court theme (colors and fonts). The court board itself stays.

## Look and feel

### Colors (CSS variables in `base.html`)
| Name | Use | Value |
|---|---|---|
| `--green` | Header, buttons, table heads | `#0f3b2c` (dark green) |
| `--green-2` | Hover, page banner | `#164d3a` |
| `--gold` | The one accent: underlines, top seed, active tab, main call to action | `#c8a24a` (muted gold) |
| `--ink` | Text | `#16211b` |
| `--paper` | Page background | `#f3f4f1` |
| `--line` | Card and table borders | `#dde2dc` |
| `--muted` | Small labels | `#6b766f` |

Flat colors only. No gradients, no glow, no big shadows (one soft 1px shadow on cards at most), no emoji, no purple.

### Type
- Google Fonts: "Barlow Condensed" (600, 700) for headings, labels, scores, and the logo. "Barlow" (400, 600) for body text. One `<link>`.
- Headings uppercase with a little letter spacing. Section headings get a short gold bar under them (left aligned), not a full-width line.
- Scores and standings numbers use tabular figures so columns line up.

### Header and footer
- Navbar: dark green, a 3px gold line underneath. The brand is a small logo mark plus "WACO REGIONAL" (small, gold) stacked over "PICKLEBALL" (bold, white). The logo mark is a small inline SVG: a gold circle with a few dark holes, like a pickleball. No image files (Render doesn't serve static files).
- Nav links in condensed uppercase. "Log out" stays a POST form styled like a link.
- Phone menu button gets `aria-label="Toggle navigation"`.
- A simple dark green footer: "Waco Regional Pickleball" and "Scores update when you refresh the page."

### Page banner
Tournament and division pages open with a dark green band across the top of the content: a small gold label line ("TOURNAMENT" or the tournament name), the big page title, then a row of small facts (start date, weeks, courts, ranked by, games to 11...). This replaces the plain h1 and the details card or inline list. The home page gets a shorter version: the site name and one line about it.

### Home page: tournaments like a fixtures list
Each tournament is a white row card. On the left, a date block (month in small gold caps over the day number, big). Then the name, and "1 night" or "4 weeks" and the division count. The whole row is a link.

### Buttons, cards, tables
- Primary buttons: dark green. The "Join this tournament" button and "Build schedule" are gold with dark text (the main call to action on the page).
- Small admin buttons stay outline buttons in a row labeled "Admin tools" so spectators and admins can tell them apart.
- Cards: white, `--line` border, 4px corners.
- Standings: a league table. Dark green header row with white condensed caps. The seed column is bold, and the number 1 seed gets a gold left border. Dropped teams are muted.
- Teams list: white card rows, the team name bold, players in muted text.
- Forms (`bootstrap_form`) keep Bootstrap's layout, restyled through the variables (focus ring in gold).
- Court board: dark green court headers, the time column in `--green-2`, and white cells with a thin border instead of light green. Otherwise unchanged.

### Page titles
`base.html` gets `{% block title %}Waco Regional Pickleball{% endblock %}`. The tournament and division pages set "<name> · Waco Regional Pickleball". Forms can keep the default.

## The rounds view (March Madness style)

### Switching views
The Schedule section gets two tabs: **Court board** and **Rounds**. They're plain links that add `?view=rounds` or `?view=board` to the division page URL. The view reads `request.GET.get('view')`. The default is the board. The active tab is underlined in gold. No JavaScript.

### What a "round" is
- Scramble: its real `round_number`.
- Doubles: each start time on a night is one round ("Round 1 · 6:00 PM", "Round 2 · 6:30 PM"). Games with no time yet go in a last column, "No time yet". Multi-week leagues show one strip per week, titled like the court board ("Week 2").

### helpers.py
`schedule_rounds(games)`: returns a list of rounds in order, each `{'title': 'Round 1', 'time': <time or None>, 'games': [...]}`.
- Doubles games are grouped by `start_time`, sorted by time. Within a round, games are ordered by court.
- Scramble games are grouped by `round_number`. A round's time is its earliest game time (or None).
- Games without a time go last in a round titled "No time yet" (doubles only).

### Seeds
Each matchup card shows each side's current seed (its position in the standings, 1 = first), like a bracket. The division view builds `seeds = {team.id: rank}` from the standings it already computes and sets `game.seed1` / `game.seed2` (scramble: `game.seed_a1` and so on) the same way it sets `game.can_score` today.

### The card (`round_match.html` for doubles, scramble uses the same layout)
```
┌───────────────────────────┐
│ 3  Kitchen Crew        11 │   winner row: bold, gold seed
│ 2  Lob Stars            9 │   loser row: muted
├───────────────────────────┤
│ Court 2 · Final           │   small footer: court and status
└───────────────────────────┘
```
- The status is "Upcoming", "Final", or "Forfeit".
- The Edit / Enter score links show in the footer for the same people as on the board.
- Scramble: each side shows both partners' names, one per line, with seeds.

### Layout
Rounds sit side by side as columns (CSS flexbox), each about 15rem wide, with the round title and time at the top in condensed gold caps. Cards in a column are spaced evenly. On a phone the strip scrolls sideways inside its own box, and the page itself doesn't.

## Not changed
Models, URLs (except the `?view=` parameter the division page reads), forms, and every other view's logic. All existing tests keep passing.

## Tests
- The division page with `?view=rounds` shows "Round 1" and each team's name. Without it, it shows the court board (a "Court 1" header).
- `schedule_rounds`: doubles grouped by time and sorted, untimed games last under "No time yet". Scramble grouped by round number.
- Seeds: the team ranked first in the standings shows seed 1 on its cards.
- The tournament page `<title>` contains the tournament name.

## Acceptance tests
- Home, tournament, division, login, register, and a form page all use the new look. Nothing looks like a default Bootstrap page.
- Tuesday League → Rounds tab: each week shows Round 1 (6:00 PM) with 2 games and Round 2 (6:30 PM) with 1 game. Seeds match the standings, and winners are bold.
- Friday Scramble → Rounds tab: 7 round columns with partners listed.
- Phone width: the rounds strip and the court board scroll sideways, and the page doesn't.
- Logged out: no Edit or score links on either view.
- Every earlier acceptance test still passes.
