# Waco Regional Pickleball League App

This is a Django web app I built for my class, based on what the Director of Pickleball at Waco Regional asked for. It lets her set up leagues and one-day tournaments, build schedules, assign courts and times, and record scores, and it lets anyone check schedules and standings without logging in.

## Live site

**URL:** https://django-project-2-pickleball.onrender.com/

The live site starts from the data in this repo every time Render restarts, so anything you change there goes away on the next restart.

## Demo logins

All demo accounts use the same password: `a;sldkfj`

New accounts give a first and last name when they register. Names show next to usernames, like "Pat Smith (player1)".

| Username | What it is | What to try |
|---|---|---|
| `director` | Dana Hill, the director. A staff user, so she can create tournaments, and the admin of every demo event. | Create a tournament, add a division, build a schedule, auto-fill times, enter scores, drop a team. |
| `coadmin` | Chris Ortiz, a second admin of the Tuesday League (not staff). | Manage that league. Can't create new tournaments. |
| `player1` | Pat Smith. On "Dink Dynasty" in the Tuesday League, and "Pat (player1)" in the Friday Scramble. | See schedules and standings. In the Winter Classic, click "Join this tournament", then "Join as partner" on Spin Doctors. No admin links, no "Create a tournament". |
| `player2` | Sam Lee, player1's partner on "Dink Dynasty", "Sam (player2)" in the scramble, and captain of "Spin Doctors" in the Winter Classic (looking for a partner). | Same as player1. |
| Spectator | No login needed. | Open the home page, click an event, then a division. Try both the Court board and Rounds tabs. |

There are four demo events, one of each kind:

- **Waco Regional Tuesday League** (Nov 3, 4 weeks): a multi-week league with one division (Beginner Women's doubles, 4 teams). Fully played. "Lob Stars" dropped out after week 2, so their later games show as forfeits.
- **Waco Regional Saturday Shootout** (Nov 21, one day): the most common kind of event. Three doubles divisions (Beginner mixed with 6 teams, Intermediate women's with 5, Advanced men's with 4) share 4 courts from 9:00 AM to 12:30 PM. No team or court is ever booked twice at once. Fully played.
- **Waco Regional Friday Scramble** (Nov 27, one night): 8 players, and every player partners every other player once over 7 rounds. Fully played.
- **Waco Regional Winter Classic** (Jan 16, upcoming): registration is open and no schedule is built yet, so you can register, join, and sign up a team or a scramble player.

Every score shows who entered it ("Entered by Dana Hill (director)"). In the Friday Scramble, players entered their own scores, so most of Pat's and Sam's games show their names. Forfeits show no name.

Standings rank by wins and losses (win %) first, then points scored, then point differential (+/-). The page shows that order above each table. Every finished division has two teams with the same record and the same points, so +/- decides, and you can see each tiebreaker without entering scores:

| Event and division | Same record and same points | Decided by +/- |
|---|---|---|
| Tuesday League | Dink Dynasty and Drop Shot Divas: 5-1, 51 points | Dink Dynasty +14, Drop Shot Divas +12 |
| Saturday Shootout, Beginner mixed | Net Ninjas and Paddle Pals: 4-1, 52 points | Net Ninjas +21, Paddle Pals +7 |
| Saturday Shootout, Intermediate women's | Lob Queens and Spin Sisters: 3-1, 39 points | Lob Queens +11, Spin Sisters +8 |
| Saturday Shootout, Advanced men's | Big Dinkers and Kitchen Crashers: 2-1, 31 points | Big Dinkers +9, Kitchen Crashers +8 |
| Friday Scramble | Dev and Amy: 1-6, 53 points | Dev -20, Amy -23 |

Other ties are decided one step earlier, by points (for example Ben and Pat in the scramble, both 5-2). In the Tuesday League, Kitchen Crew and Lob Stars are both 1-5, and Lob Stars is last because dropped teams always go last. Forfeits count as a win or loss but add no points.

## What the director asked for

| What she asked for | What the app does |
|---|---|
| Run multi-week leagues and one-day tournaments | One "tournament" covers both. A one-day event is just a tournament with 1 week. |
| Different divisions (skill levels, mixed, men's, women's) | Each tournament has divisions, like "Beginner Women's doubles", each with its own teams, schedule, and standings. |
| Let players sign up | Any logged-in player can click "Join this tournament". The join code and join link also work. Then they create a team or join one as the partner. |
| Invite players by text or email | The admin can copy the join link and text or email it. The admin can also invite a user inside the app: the invite shows up in that user's Inbox (the navbar shows how many are waiting), where they accept or decline it. |
| Let her type in teams herself | Admins can add teams by name, no player accounts needed. |
| Build the schedule for her | One button builds a round robin for every week, so teams rotate opponents. |
| Limit how often two teams meet in one night | Each division sets "once" or "twice" a night, and the app refuses a schedule that breaks it. |
| She only has 4 courts | Courts and times can be set per game. The app refuses a court that doesn't exist or a game that overlaps another game on the same court. |
| Don't make her set every week by hand | "Copy week 1 to all weeks", "Auto-assign courts", and "Auto-fill times" (games start in waves, spaced by the game length). |
| Record scores | Admins can always enter or fix scores. For big events she can let players enter their own game's score. |
| Standings | Each division ranks teams by wins and losses or by total points (her choice per tournament). In wins mode the order is win %, then points scored, then point differential (+/-), and the page shows that order above the table. Dropped teams are listed last. |
| Handle teams that drop out | Dropping a team turns its unplayed games into forfeits. Games already played stay as they were. |
| People who just want to watch | Schedules, scores, and standings are public. No login needed. |
| Scrambles | A scramble division where players sign up alone and every player partners every other player once. |

### Things I added while building it

- Only staff users (set in /admin) can create tournaments, so random accounts can't fill the home page.
- The site superuser can manage every tournament. When a division is full, the superuser can raise its max teams and then add the team.
- Game length is saved per tournament, and a division can override it. The court check uses it, so a 6:15 game can't overlap a 6:00 game on the same court.
- "Points to win" (usually 11) and "win by 2" are set per tournament, and a division can override them. When players enter their own scores, impossible scores like 8 - 5 or 11 - 10 are refused. Admins can enter anything, for example a game stopped early.
- Ties are refused everywhere, since pickleball games can't end tied.
- After the schedule is built, admins can still add a late team until scores are entered, then rebuild.

## Assumptions I made

I made these choices where the requirements didn't say. Each one can change if the director wants something different.

1. A league and a one-day tournament are the same thing in the app. A one-day event has 1 week.
2. Each division is scheduled on its own. The app makes a round robin list of matchups and keeps cycling through it until every week is full, so opponents rotate across the league.
3. "Once" or "twice" a night limits how many times the same two teams can play each other in one night.
4. "Copy week 1" copies courts and start times to the same game numbers in later weeks. It never changes who plays whom.
5. A forfeit counts as a win for the opponent and a loss for the team that dropped out. It shows as the division's points to win to 0 (usually 11 to 0), but it adds no points or +/- in the standings, so nobody gets free points from a dropout.
6. Spectators see new scores when they refresh the page.
7. To invite people by text or email, the admin copies the join link and sends it herself. Invites inside the app go to the player's Inbox instead.
8. Once a division's schedule is built, players can't sign up anymore. Admins can still add a late team until scores are entered.
9. When players enter their own scores, the first score entered stands. Admins can always change it.
10. Teams an admin types in don't need player accounts.
11. A scramble is one night, and it needs a player count that divides by 4 (4, 8, 12, ...).

## Not built, and why

| Not built | Why |
|---|---|
| AI or typing a league description in plain English | Out of scope for this class project. The forms are quick to fill in. |
| Sending emails or texts | Needs an outside service. The admin copies the join link and sends it herself. |
| Live score updates without refreshing | Needs JavaScript, and the class rules for this project are Django templates only. Refreshing shows new scores. |
| Playoff brackets | The director asked for league play. Standings already give the seeds. |
| Checking a player's gender for men's or women's doubles | Not something the app should judge. The director handles it in person. |
| Editing tournament or division settings after creation | Keeps the app simple. Mistakes can be fixed in /admin. (The one exception is raising a full division's max teams.) |
| Dropouts in scramble | Every player partners everyone, so one dropout breaks the whole night's pairings. |
| Calendar dates for each week | The start date is shown. Weeks are numbered, which is how the league is run. |

## How to run it locally

You need Python 3.12 (3.11 should also work).

```
python -m venv djangovenv
djangovenv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Then open http://127.0.0.1:8000/ and log in with one of the demo accounts above. On Mac or Linux, activate with `source djangovenv/bin/activate` instead.

To make your own admin account for /admin, run `python manage.py createsuperuser`.

Debug mode is on when you run it locally and off on Render (Render sets a `RENDER` variable, and the settings check for it). The live site reads `SECRET_KEY` from Render's environment settings. `python manage.py check --deploy` still warns about HSTS and SSL redirects. Render already serves the site over HTTPS, so I left those off. With debug off, /admin loads without its styling because Render doesn't serve static files. It still works.

Run the tests with `python manage.py test`.
