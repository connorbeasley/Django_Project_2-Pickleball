# Test plan (draft)

Every scenario we want the app to handle, written down before any fixes are coded.
Once this list is agreed on, the failing and new items get turned into numbered specs (14, 15, ...)
and, where practical, into Django tests in `tournaments/tests.py`.

**Status column**
- **OK**: works today (checked by reading the code).
- **BUG**: broken today.
- **NEW**: a feature we decided to add.
- **?**: depends on an open question at the bottom.

**Test column**
- **Auto**: becomes a Django test.
- **Hand**: checked by hand in the browser.

**Ship tonight?** Items marked with a star (*) should be done before the Dec 3, 11:59 PM deadline. Everything else can come after.

---

## Decisions already made

1. DEBUG off in production. /admin can look unstyled. `SECRET_KEY` is read from Render's environment.
2. "Copy week 1" copies week 1's time slots (times and courts). The app then arranges each later week's real games into those slots so no team plays twice at once.
3. Standings in "wins and losses" mode rank by wins and losses (win %), then points scored, then point differential (+/-), then name. (Changed Dec 3: points now come before +/-.) Forfeits count as a win or loss but add no points or +/-. Dropped teams always rank last. A line at the top of the standings explains this.
4. Each week shows its date (start date + 7 days per week).
5. Usernames stay visible. Registration also asks for first and last name.
6. Add a "My games" page for players.
7. The division page reloads itself once an hour (`<meta http-equiv="refresh">`, no JavaScript).
8. The court board only shows courts that have games on it.
9. Not doing: hiding "(Added by admin)".

### Answers to the open questions (Dec 3)

| Q | Decision |
|---|---|
| Q1 | "Once / twice" stays per night. Before building, the division page shows how many games the settings make and about how many times each pair plays. |
| Q2 | No court checkboxes. Auto-fill uses any free court, lowest number first, skipping courts other divisions use at that time. |
| Q3 | Players can't enter a score before the game's date. Admins can always. `TIME_ZONE = 'America/Chicago'`. |
| Q4 | Hourly reload on the division page only. |
| Q5, Q7 | Home page ordered In progress, then Upcoming (soonest first), then Finished. Each shows its dates and a status label. |
| Q6 | Names show next to usernames: "Pat Smith (player1)". Old accounts with no name show just the username. |
| Q8 | Courts: any number, at least 1. |
| Q9 | Division form labels say "(not used for scramble)" on games per night and meetings per night. |
| Q10 | Before building, warn about uneven game counts ("Teams will play 2 or 3 games each"). |
| Q11 | Keep "Auto-assign courts", rewritten to use the same no-double-booking helper. |
| Q12 | Back-to-back games are fine. Only rule: never two games at the same time. |
| Q13 | Add a W% column (like .667). Show how the standings are ordered so people understand the ranking (the line above the table, plus each tiebreak in order). |
| Q14 | Two dropped teams: the forfeit win stays with whoever dropped second. |
| Q15 | Dropping a team before the schedule exists deletes the team and frees the spot. The confirm page says so. |
| Q16 | Scramble is allowed in multi-week tournaments. The admin picks which week (new `week` field on Division, used only for scramble, default 1). Its board shows that week's date. |
| Q17 | My games: upcoming first (with Enter score links), then past games with scores. |
| Q18 | Admins can re-invite someone who declined. The old invite goes back to pending. |
| Q19 | Inbox holds tournament invites only. |
| Q20 | Navbar shows "Inbox (2)" using a small context processor. |
| Q21 | Admins see the invite list (waiting, accepted, declined) on the tournament page. |
| Q22 | No team invites for now. "Join as partner" stays. |
| Q23 | Admin picks the person from a list. The list leaves out people who are already members or already have a waiting invite. |
| Q24 | Changed Dec 3: every tournament is open. Any logged-in user can click "Join this tournament". The code, link, and invites are extra ways in. No new field, so F12 is dropped. |
| Q25 | Hide the Join button when every division is full or every schedule is built. Admins can still add teams after registration closes. |
| Q26 | A captain with a partner leaves: the partner becomes captain, and the team keeps its name and spot ("Looking for a partner"). |
| Q27 | Deleting a tournament: staff users who are admins of it, plus the superuser. Co-admins who aren't staff can't. |
| Q28 | Tournaments with scores can be deleted. The confirm page adds "Scores have been entered. Standings will be lost." |
| Q29 | "Entered by player1" shows to everyone, on the game card under the score. |
| Q25b | When a division is full, **any** tournament admin (not just the superuser) can raise its max teams. Still blocked once scores are entered. |

---

## A. Deployment and security

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| A1* | Live site, visit `/does-not-exist/` | Custom "Page not found" page with a link home. No URL list. | BUG | Hand |
| A2* | Live site, a view crashes | Custom "Something went wrong" page. No traceback. | BUG | Hand |
| A3* | `SECRET_KEY` | Read from an environment variable. Local runs fall back to a dev key. | BUG | Hand |
| A4* | `python manage.py check --deploy` with DEBUG off | No errors. Warnings understood and listed in the README. | BUG | Hand |
| A5* | Bootstrap and our styles with DEBUG off | Still load (CDN + inline styles). | OK | Hand |
| A6 | /admin with DEBUG off | Works, unstyled. Accepted. | OK | Hand |
| A7* | Render redeploys | Site starts from the committed `db.sqlite3` with the fixed demo data. | OK | Hand |

## B. Accounts

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| B1 | Register with username, first name, last name, password | Account created, logged in, lands on home. | NEW | Auto |
| B2 | Register with first or last name blank | Form error on that field. | NEW | Auto |
| B3 | Register with a taken username, mismatched passwords, or a weak password | Django's normal errors. | OK | Hand |
| B4* | Log out with the navbar button | Logged out, "You have been logged out" page. | OK | Hand |
| B5* | Visit `/users/logout/` with a GET | Not logged out (405 or redirect). | BUG | Auto |
| B6* | Visit `/users/password_reset/` or `/users/password_change/` | 404. These pages are removed (no email is set up). | BUG | Auto |
| B7 | Log in with a wrong password | "Your username and password didn't match." | OK | Hand |
| B8 | Logged out, open an admin URL, log in | Lands back on the page they wanted (`next`). | OK | Hand |
| B9 | Navbar when logged in | Shows "Hello, username", Home, My games, Join with a code, Log out. | NEW | Hand |
| B10 | Where first and last name show up | ? (see open question Q6) | ? | Hand |

## C. Home page

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| C1 | Home page list | Each tournament shows its name and dates ("Dec 1 to Dec 22" or "Dec 4" for one night). | NEW | Hand |
| C2 | Order | Soonest or current first, finished events last. | ? (Q7) | Auto |
| C3 | Staff user | Sees "Create a tournament". | OK | Hand |
| C4 | Non-staff or logged out | No "Create a tournament". | OK | Hand |
| C5 | No tournaments | "No tournaments yet." | OK | Hand |

## D. Creating a tournament

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| D1 | Valid one-night event (1 week) | Saved, creator is admin and member, lands on tournament page. | OK | Auto |
| D2 | Valid 4-week league | Saved. | OK | Auto |
| D3 | Name blank | Form error. | OK | Hand |
| D4* | 0 weeks | Form error ("At least 1"). | BUG (0 is accepted) | Auto |
| D5* | 0 courts | Form error. Today this saves, then "Auto-assign courts" crashes (divide by zero). | BUG | Auto |
| D6 | More than 4 courts (for example 6) | Allowed? | ? (Q8) | Auto |
| D7* | Game length 0 | Form error. | BUG | Auto |
| D8* | Points to win 0 | Form error. | BUG | Auto |
| D9 | Start date in the past | Allowed (the director may enter a league that already started). | OK | Hand |
| D10 | Non-staff user opens `/tournaments/new/` | 404. | OK | Auto |
| D11 | Join code | 6 characters, unique, made by the app. | OK | Auto |

## E. Tournament page and admins

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| E1 | Admin sees join code and join link | Yes. | OK | Hand |
| E2 | Admin sees "Email invite" and "Text invite" links | `mailto:` and `sms:` links with the join link filled in. | NEW | Hand |
| E3 | Non-admin or logged out | No join code, no admin card. | OK | Auto |
| E4 | Tournament details | Shows start date and, for leagues, the end date (last week's date). | NEW | Hand |
| E5 | Add an admin by a real username | Added as admin and member, success message. | OK | Auto |
| E6 | Add a username that doesn't exist | "No user with that username." | OK | Auto |
| E7 | Add someone who is already an admin | "X is already an admin." (today it says "is now an admin" again) | BUG (small) | Auto |
| E8 | Co-admin logs in | Can do everything in this tournament, nothing in others. | OK | Auto |
| E9 | Removing an admin | Not supported (fix in /admin). Out of scope. | OK | |

## F. Joining a tournament

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| F1 | Type a valid code | Joined, success message, lands on tournament page. | OK | Auto |
| F2 | Lowercase code | Works. | OK | Auto |
| F3 | Wrong, blank, or too-long code | Clear error. | OK | Auto |
| F4 | Open the join link logged out | Asked to log in (or register), then joined. | CHECK: the "Register" link loses `next`, so a brand-new player has to click the link again after signing up. | Hand |
| F5 | Join twice | No error, just "You joined" again. Fine. | OK | Hand |
| F6 | Bad code in the link | 404. | OK | Auto |
| F7 | Logged-in non-member opens a tournament page | Sees a "Join this tournament" button (small POST form). Clicking it makes them a member, with "You joined ...". No code needed. | NEW | Auto |
| F8 | Logged-out visitor opens a tournament page | Sees "Log in or register to join", which brings them back to this page afterward. | NEW | Hand |
| F9 | Member or admin opens the tournament page | No join button. Maybe "You're in this tournament." | NEW | Auto |
| F10 | Join button by GET | Nothing changes. | NEW | Auto |
| F11 | Non-member opens a division page | Instead of "Create a team", sees "Join this tournament to sign up" with the join button. Today they see nothing and don't know why. | NEW | Hand |
| F12 | Tournament the admin made invite-only (if Q24 says yes) | No join button. "This tournament is invite only. Ask the director for a code." Code, link, and invites still work. The join URL refuses with the same message if posted to directly. | ? (Q24) | Auto |
| F13 | A tournament's divisions are all full, or every schedule is built | Joining still works (they can watch, or be added later). Or hide the button? | ? (Q25) | Hand |

## G. Creating a division

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| G1 | Each level × each format | Saves, shows the right label. | OK | Auto |
| G2* | Max teams 0 or 1 | Form error ("At least 2"). | BUG | Auto |
| G3* | Games per night 0 (doubles) | Form error. | BUG | Auto |
| G4 | Scramble with max players not divisible by 4 (for example 10) | Form error, since a scramble can never be built with 10. | BUG | Auto |
| G5 | Scramble form asks for games per night and meetings per night, which scramble ignores | ? Hide or label "(not used for scramble)". | ? (Q9) | Hand |
| G6 | Division's own game length / points / win by 2 | Override the tournament's. | OK | Auto |
| G7 | Non-admin opens new division URL | 404. | OK | Auto |

## H. Teams and players

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| H1 | Member creates a team | They are captain, "Looking for a partner". | OK | Auto |
| H2 | Second member joins as partner | Team shows both usernames. | OK | Auto |
| H3 | Player tries to be on two teams in one division | Refused. | OK | Auto |
| H4 | Player on teams in two different divisions | Allowed. | OK | Auto |
| H5 | Non-member opens create team | 404. | OK | Auto |
| H6 | Division full | Player: "This division is full." Superuser: sent to raise max teams. | OK | Auto |
| H7 | Schedule built | Players can't sign up. Admin can add a late team until a score exists. | OK | Auto |
| H8 | Two teams with the same name in one division | Refused ("A team with that name already exists"). | BUG (allowed) | Auto |
| H9 | Admin adds a team by name | No accounts linked. | OK | Hand |
| H10 | Scramble: player signs up alone with their name | Listed as a player. Can't sign up twice. | OK | Auto |
| H11 | Scramble: full division | "This division is full." | OK | Auto |
| H12 | Join a team that already has a partner | "This team isn't looking for a partner." | OK | Auto |
| H13 | Join as partner by GET | Nothing changes, redirect. | OK | Auto |
| H14 | Raise max teams after scores exist | Refused with a message (today it saves, then bounces). | BUG (small) | Auto |

## I. Building the schedule

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| I1 | 0 or 1 active teams | "Add at least 2 teams first." | OK | Auto |
| I2 | 2, 3, 4, 5, 6, 8 teams, 1 week (one night) | Correct number of games. With "once", every game is a different pair. | OK | Auto |
| I3 | Odd team count | Round robin works (one team sits out each round). | OK | Auto |
| I4 | 4 teams, 4 weeks, 3 per night | 12 games, every pair plays twice over the league. | OK | Auto |
| I5 | Games per night more than the pairs allow | Error naming the max. | OK | Auto |
| I6 | "Twice" lets each pair meet twice in a night | Yes. | OK | Auto |
| I7 | Dropped teams | Left out of the build. | OK | Auto |
| I8 | Build twice | Second build replaces the first, never duplicates. | OK | Auto |
| I9 | Rebuild after times were set | Today it wipes all times and courts with no warning. Should ask first (confirm page). | BUG | Hand |
| I10 | Rebuild after a score exists | Refused. | OK | Auto |
| I11 | Build by GET | Nothing changes. | OK | Auto |
| I12 | One night, fairness: does every team get about the same number of games? | With 5 teams and 6 games, some teams play 3 and some 2. Show games per team on the division page? | ? (Q10) | Auto |

## J. Times and courts (the big one)

The fix: one helper places games into time slots. A game goes in the earliest slot where neither team is already playing, using the lowest-numbered free court. Courts already used by **another division** in the same tournament and week at that time count as taken. Games that don't fit go under "Needs a court and time" with a warning.

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| J1* | Auto-fill times: 4 teams, 3 games, 4 courts | No team in two games at one time. Today all 3 go at 6:00 and one team plays twice at once. | BUG | Auto |
| J2* | Auto-fill times, every team count 2 to 8, "once" and "twice", 1 to 4 weeks | No team twice in any (week, time). Courts used from 1 up with no gaps. | BUG | Auto |
| J3* | Copy week 1 (demo league) | Every week uses week 1's slots, no team double-booked. Today weeks 2 and 4 double-book Kitchen Crew. | BUG | Auto |
| J4* | Copy week 1 when a later week's games can't fit week 1's slots | Leftover games go to "Needs a court and time", with a warning. | NEW | Auto |
| J5* | Edit a game into a slot where one of its teams is already playing | Form error: "Kitchen Crew is already playing at 6:00 PM." | BUG | Auto |
| J6 | Edit a game onto a court already used at an overlapping time | Error names the other division (already works). | OK | Auto |
| J7 | Court outside 1 to num_courts | Error. | OK | Auto |
| J8 | Back-to-back games on one court (6:00 and 6:30, 30 min games) | Allowed. | OK | Auto |
| J9* | **One night, two or three divisions sharing 4 courts.** Auto-fill division A, then B | B fills the courts A left open, then later times. No clash warnings. Today B lands on A's courts and gets a warning. | BUG | Auto |
| J10 | Choose which courts a division uses (for example only courts 3 and 4) | ? Auto-fill form gets checkboxes for courts. | ? (Q2) | Auto |
| J11 | Scramble auto-fill times | Round 1 at the first time, each round one game length later. Courts 1 up. | NEW | Auto |
| J12 | Scramble with 20 players (5 games a round, 4 courts) | Game 5 of a round goes to the next time slot, not two games on court 1. | BUG | Auto |
| J13 | Scramble and doubles division in the same one-night tournament | They can't share a court and time. Today the court checks don't look across the two kinds. | BUG | Auto |
| J14 | Auto-assign courts button | Same helper, so it also never double-books. Or remove it, since auto-fill does both. | ? (Q11) | Hand |
| J15 | Admin clears a game's court or time | Game moves to "Needs a court and time". | OK | Hand |
| J16 | A team plays two games in a row | Allowed. (Rest time between games?) | ? (Q12) | Auto |
| J17 | GET on auto courts / copy week 1 | Nothing changes. | OK | Auto |

## K. Division page display

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| K1 | Board only shows courts with games | Demo week 1 shows courts 1 to 3, no "Court 4 Open". | NEW | Auto (helper) |
| K2 | Week headings | "Week 2 · Tue, Dec 8". One-night events: just the date. Scramble: the date, not "Tonight". | NEW | Auto |
| K3 | Game labels | "Upcoming", "Final", or "Forfeit" on each game. | NEW | Hand |
| K4 | Standings explanation line | Above the table, the ranking order as numbered steps: 1. Wins and losses (win %) 2. Points scored 3. Point differential (+/-). Plus: forfeits count as a win or loss but add no points, and dropped teams are listed last. (Points mode gets its own line.) | NEW | Hand |
| K5 | Jump link to standings near the top | Yes. | NEW | Hand |
| K6 | Page reloads itself once an hour | Division page only. | NEW | Hand |
| K7 | Logged out | Schedule, scores, standings visible. No Edit, Score, Drop, or Build buttons. | OK | Auto |
| K8 | Phone width | Board scrolls sideways, page doesn't break. | OK | Hand |
| K9 | Page `<title>` names the page ("Tuesday League · Waco Regional Pickleball") | Yes. | NEW | Hand |
| K10 | Phone menu button has an accessible name | `aria-label="Toggle navigation"`. | NEW | Hand |

## L. Scores

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| L1 | Player, own game, players can enter scores, valid score | Saved. | OK | Auto |
| L2 | Same, but setting is off | 404. | OK | Auto |
| L3 | Player, someone else's game | 404. | OK | Auto |
| L4 | Player edits a score already entered | 404 (first score stands). | OK | Auto |
| L5 | Player: 11-10, 10-8, 13-10 (win by 2 on) | Refused with the right message. 11-9 and 12-10 accepted. | OK | Auto |
| L6 | Tie, negative, blank, letters | Refused. | OK | Auto |
| L7 | Admin enters anything (for example 7-3, game stopped early) | Allowed, by design. | OK | Auto |
| L8 | Player enters a score before the game's date | ? Refused ("This game is on Tue, Dec 8"). | ? (Q3) | Auto |
| L9 | Admin edits a forfeit game's score | Forfeit tag is cleared. Today it stays. | BUG | Auto |
| L10 | Admin changes a score so the winner flips | Standings update. | OK | Auto |
| L11 | Score form shows which game it is (teams, week, time, court) | Check each score page. | CHECK | Hand |

## M. Standings

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| M1* | Wins mode: 2-1 vs 2-2 | 2-1 ranks higher (win %). Today 2-2 can rank higher. | BUG | Auto |
| M2* | Wins mode: 0-3 vs 0-4 | 0-3 higher (same win %, better +/- usually; fewer losses). | BUG | Auto |
| M3* | Same win % | More points first, then higher +/-, then name. | BUG | Auto |
| M4* | No games played | 0%, sorted by name. No crash. | CHECK | Auto |
| M5* | Forfeits | Count as W or L. Add nothing to points or +/-. | BUG | Auto |
| M6* | Dropped team with a good record | Still listed below every active team. | BUG | Auto |
| M7 | Points mode | Points, then +/-, then win %, then name. Forfeits add no points. | BUG (forfeit points) | Auto |
| M8 | Scramble standings use the same rules | Yes. | BUG | Auto |
| M9 | Unscored games | Not counted. | OK | Auto |
| M10 | Show a W% column | ? Helps players see why they're ranked where they are. | ? (Q13) | Hand |

## N. Dropouts

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| N1 | Drop a team with played and unplayed games | Played games unchanged. Unplayed become forfeit wins for the opponent. | OK | Auto |
| N2 | Drop the same team twice | Error message. | OK | Auto |
| N3 | Drop by GET | Confirm page only, nothing changes. | OK | Auto |
| N4 | Drop team B after team A dropped, and they had an unplayed game | A's drop already gave B that win. Keep it, or turn it into "no result"? | ? (Q14) | Auto |
| N5 | Drop a team before the schedule is built | Today it stays in the division and takes a spot. Better: refuse and say "Delete them in /admin", or just remove them. | ? (Q15) | Auto |
| N6 | Scramble drop | "Dropouts aren't supported in scramble." | OK | Auto |
| N7 | One-night event: team leaves halfway | Same as N1. | OK | Auto |

## O. Scramble

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| O1 | 4, 8, 12, 16 players | n - 1 rounds, everyone partners everyone once, nobody twice in a round. | OK | Auto |
| O2 | 6 or 10 players | "Scramble needs 4, 8, 12... players." | OK | Auto |
| O3 | Player enters own score (setting on) | Allowed once. | OK | Auto |
| O4 | Auto-fill times | See J11 and J12. | NEW | Auto |
| O5 | Scramble in a multi-week tournament | Which night is it on? | ? (Q16) | Hand |

## P. My games (new page)

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| P1 | Player on teams in two tournaments | Lists every game they're in, grouped by tournament and division, soonest first, with date, time, court, opponent, and score. | NEW | Auto |
| P2 | Game they can score | "Enter score" link. | NEW | Auto |
| P3 | Scramble player | Their scramble games show with partner and opponents. | NEW | Auto |
| P4 | Player on no teams | "You're not on any teams yet." with a link to Join with a code. | NEW | Auto |
| P5 | Logged out | Sent to log in. | NEW | Auto |
| P6 | Past games | Shown below upcoming ones (or hidden?). | ? (Q17) | Hand |

## P2. Invites and inbox (new feature)

How players get into a tournament today: they type the join code, or open the join link the admin sends them. Both still work. This adds a third way that stays inside the app.

Rough design (needs a new model, so it gets its own spec and a line in `specs/01-models.md`):
- `Invite` model: `tournament`, `user` (who is invited), `invited_by`, `status` ('pending', 'accepted', 'declined'), `date_added`.
- On the tournament page, admins get "Invite a player": type a username, the invite is saved.
- Logged-in users get an "Inbox" link in the navbar. The inbox lists their invites with Accept and Decline buttons (small POST forms, Pattern 5).
- Accept makes them a member and takes them to the tournament page. Decline marks it declined.

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| T1 | Admin invites a real username | Invite saved. "Invite sent to player1." | NEW | Auto |
| T2 | Admin invites a username that doesn't exist | "No user with that username." | NEW | Auto |
| T3 | Admin invites someone who is already a member | "player1 is already in this tournament." No invite. | NEW | Auto |
| T4 | Admin invites someone who already has a pending invite | "player1 already has an invite." No duplicate. | NEW | Auto |
| T5 | Admin invites someone who declined before | ? Allowed again, or blocked? | ? (Q18) | Auto |
| T6 | Non-admin opens the invite URL | 404. Logged out: login page. | NEW | Auto |
| T7 | Invited user opens Inbox | Sees the invite: tournament name, dates, who invited them, Accept and Decline. | NEW | Auto |
| T8 | Accept | Becomes a member, invite marked accepted, lands on the tournament page with "You joined ...". | NEW | Auto |
| T9 | Decline | Invite marked declined, disappears from the pending list. Not a member. | NEW | Auto |
| T10 | Accept or decline by GET | Nothing changes. | NEW | Auto |
| T11 | User tries to accept someone else's invite (changes the id in the URL) | 404. | NEW | Auto |
| T12 | Accept an invite that was already accepted or declined | Message, nothing changes. | NEW | Auto |
| T13 | User joins with the code while an invite is pending | Joined. The pending invite is marked accepted (or just disappears from the inbox). | NEW | Auto |
| T14 | Empty inbox | "No invites right now." | NEW | Hand |
| T15 | Navbar shows how many invites are waiting ("Inbox (2)") | ? | ? (Q20) | Hand |
| T16 | Admin can see who has been invited and who hasn't answered | ? List on the tournament page. | ? (Q21) | Hand |
| T17 | Tournament is deleted in /admin | Its invites go with it (cascade). | NEW | Auto |
| T18 | Inbox also shows other notices (partner joined your team, schedule built, your team was dropped) | ? | ? (Q19) | Hand |
| T19 | Captain invites a specific partner to their team | ? | ? (Q22) | Auto |

## X1. Leave a team or a tournament (extra, spec 23)

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| X1-1 | Partner clicks "Leave team" before the schedule is built | Partner removed. Team goes back to "Looking for a partner". | NEW | Auto |
| X1-2 | Captain with no partner leaves | Team is deleted, spot opens up. | NEW | Auto |
| X1-3 | Captain with a partner leaves | ? Partner becomes captain, or the whole team is deleted. | ? (Q26) | Auto |
| X1-4 | Captain clicks "Remove partner" before the schedule is built | Partner removed, team "Looking for a partner". | NEW | Auto |
| X1-5 | Anyone tries to leave or remove after the schedule is built | "The schedule is built. Ask an admin." Nothing changes. | NEW | Auto |
| X1-6 | Scramble player leaves before the schedule is built | Their player entry is deleted. | NEW | Auto |
| X1-7 | Leave or remove by GET | Confirm page or redirect. Nothing changes. | NEW | Auto |
| X1-8 | Someone not on the team POSTs to leave it, or a partner POSTs "Remove partner" | 404. | NEW | Auto |
| X1-9 | Member on no team clicks "Leave tournament" | No longer a member. Pending invite (if any) is not affected. | NEW | Auto |
| X1-10 | Member still on a team in this tournament tries to leave it | "Leave your team first." | NEW | Auto |
| X1-11 | Admin tries to leave the tournament | Button not shown. Admins stay members. | NEW | Auto |

## X2. Delete a tournament (extra, spec 24)

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| X2-1 | Admin opens Delete | Confirm page: "Delete <name>? This removes its 3 divisions, 12 teams, and 40 games. This can't be undone." | NEW | Hand |
| X2-2 | Admin confirms (POST) | Tournament and everything in it deleted. Home page with "Deleted <name>." | NEW | Auto |
| X2-3 | GET on the delete URL | Only the confirm page. Nothing deleted. | NEW | Auto |
| X2-4 | Non-admin or logged out | 404 / login. | NEW | Auto |
| X2-5 | Which admins can delete | ? | ? (Q27) | Auto |
| X2-6 | Tournament with scores entered | ? Still allowed, with a stronger warning? | ? (Q28) | Auto |

## X3. Who entered each score (extra, spec 25)

New field `score_entered_by` (User, can be empty) on `Game` and `ScrambleGame`. Needs a migration.

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| X3-1 | Player enters a score | Saved with `score_entered_by` = that player. | NEW | Auto |
| X3-2 | Admin enters or changes a score | `score_entered_by` = that admin (the last person to change it). | NEW | Auto |
| X3-3 | Forfeit from a drop | `score_entered_by` stays empty. Shows "Forfeit" as today. | NEW | Auto |
| X3-4 | Where it shows | ? | ? (Q29) | Hand |
| X3-5 | Old scores from before this feature | Show nothing for "entered by". No crash. | NEW | Auto |
| X3-6 | Account that entered a score is deleted | Score stays, "entered by" becomes empty (SET_NULL). | NEW | Auto |

## Q. Permissions (every URL × every kind of user)

Users: logged out, logged-in non-member, member/player, co-admin, staff who isn't an admin of this tournament, superuser.

| ID | Scenario | Expected | Status | Test |
|---|---|---|---|---|
| Q1 | Every admin URL (add admin, new division, build, auto times, auto courts, copy week 1, edit game, edit scramble game, drop) | Logged out: login page. Non-admin (including staff of other tournaments): 404. Admin and superuser: works. | OK | Auto (one test loops over all URLs) |
| Q2 | Admin of tournament X uses tournament Y's ids | 404 for all of them. | OK | Auto |
| Q3 | Edit max teams | Superuser only. | OK | Auto |
| Q4 | Score URLs | See L1 to L4. | OK | Auto |
| Q5 | Every page that changes data refuses GET | Build, auto courts, copy week 1, join team, logout, drop (confirm page). | Mostly OK, logout BUG | Auto |

## R. Full scenarios (run by hand on the live site at the end)

| ID | Scenario |
|---|---|
| R1* | **One-night tournament** (the common case): Saturday, 4 courts, 30 minute games, starting 9:00 AM. Divisions: Beginner mixed (6 teams, 6 games), Intermediate women's (5 teams, 5 games), Scramble (8 players). Build all three, auto-fill each in turn, check no court or team clash anywhere, enter scores as a player and as an admin, drop a team halfway, check standings and My games. |
| R2* | **4-week league** (the demo): build, auto-fill week 1, copy week 1, check every week has no double-booked team, scores, drop, standings. |
| R3 | **Big one-night event**: 40 teams across 4 divisions on 4 courts. Page still loads quickly and reads OK. |
| R4 | **Spectator on a phone**: home, tournament, division, standings in two clicks, readable. |

## S. Demo data (fix in the local db, then commit `db.sqlite3`)

| ID | Item | Status |
|---|---|---|
| S1* | Tuesday League: move start date into the past so scored weeks are in the past (for example Nov 17, so week 3 is today, Dec 1... or pick so the grader sees a mid-league state). | BUG |
| S2* | Re-run times on the Tuesday League with the new helper so no team is double-booked. | BUG |
| S3* | Friday Scramble: date in the past or today, to match its scores. | BUG |
| S4 | Demo players get first and last names once B1 exists. | NEW |
| S5 | Add a one-night demo tournament (R1) since that's the common case. | NEW |

---

## Open questions (all answered, see "Answers to the open questions" at the top)

- **Q1. (your old question 4, reworded)** The director said teams play each other "once or twice." Right now that setting means "how many times two teams can play each other **in one night**." For a one-night tournament, that's the same as the whole event, so it's fine. For a multi-week league, how often teams meet over the whole league just falls out of games per night × weeks (4 teams, 4 weeks, 3 a night = every pair plays twice). Is that OK, or should the director pick "each pair plays once / twice over the whole league" and have the app work out the rest?
- **Q2.** Should the director pick which courts a division uses (checkboxes on the auto-fill form, for example "courts 3 and 4 only")? This is the simplest way to meet "she chooses which courts are used when," and it works well with K1.
- **Q3.** Now that weeks have dates, should players be blocked from entering a score before the game's date? Admins could still enter anything. (Needs `TIME_ZONE = 'America/Chicago'` so "today" is right.)
- **Q4.** Hourly reload (K6): only the division page, or also the tournament page and My games?
- **Q5.** Status badges on the home page (Upcoming / In progress / Finished)? Easy once dates exist.
- **Q6.** Where should first and last names show up? Options: only in /admin, next to usernames on teams ("player1 (Pat S.)"), or on My games.
- **Q7.** Home page order: by date (current and upcoming first, finished last), or keep newest-created first?
- **Q8.** Max courts: should the form cap courts at 4 (the director only has 4), or allow more for other venues?
- **Q9.** On the division form, scramble ignores games per night and meetings per night. Leave them with a label, or have the app ignore them silently?
- **Q10.** In one-night events, uneven game counts happen (5 teams, 6 games). Show games per team before building, or just let the "Played" column show it?
- **Q11.** Keep "Auto-assign courts" as its own button, or remove it since auto-fill does courts and times together? Fewer buttons is easier for the director.
- **Q12.** Should auto-fill avoid giving a team two games in a row (a rest), or is back-to-back fine?
- **Q13.** Add a W% column to standings?
- **Q14.** Two dropped teams that had an unplayed game against each other: keep the win for whichever dropped second, or make it "no result"?
- **Q15.** Dropping a team before the schedule exists: refuse (delete in /admin), or remove the team entirely?
- **Q16.** Can a scramble division be in a multi-week tournament? If yes, which week is it on? Or only allow scramble in one-night tournaments?
- **Q17.** My games: show past games too, or upcoming only?
- **Q18.** Can an admin re-invite someone who declined?
- **Q19.** Inbox holds only tournament invites, or also notices (partner joined your team, schedule is ready, team dropped)? Notices are more work: every place that does those actions has to write a message.
- **Q20.** Show the waiting count in the navbar ("Inbox (2)")? The navbar is in `base.html`, which every page uses. So the count needs either a small context processor (a settings change, not on the CLAUDE.md "don't use" list) or no count at all, just an "Inbox" link.
- **Q21.** Should admins see a list of pending, accepted and declined invites on the tournament page?
- **Q22.** Invites to a tournament only, or should a captain also be able to invite a partner straight onto their team? That's what players will want most for doubles, but it's a bigger feature.
- **Q24.** Should every tournament be open to anyone with an account, or should the admin choose when creating it ("Anyone can join" vs "Invite or code only")? The choice needs one new field on Tournament, such as `open_to_all` (default yes). Without it, the join code becomes optional for everyone, which is fine if the director never needs a private event.
- **Q25.** Should the join button still show when every division is full or every schedule is built?
- **Q23.** Invite by username only, or should the admin be able to pick from a list of users? A list shows every account on the site to every admin, which is a privacy concern.
