# 15 - Join a tournament without a code

## Goal
Any logged-in user can join any tournament with one click. The join code and join link still work as extra ways in. Non-members who open a division page are told how to sign up instead of seeing nothing.

Covers test plan items F7 to F11 and F13 (Q24 and Q25 decisions).

## helpers.py
`open_for_signup(tournament)`: True if the tournament has no divisions yet, or at least one division where players can still sign up (`registration_closed(division)` is False and the team count is below `max_teams`). Reuses `registration_closed`.

## Pages

### Join this tournament (`tournaments/<int:tournament_id>/join/`, `join`), login required, POST button
Pattern 5. On POST:
- Already a member: info message "You're already in this tournament."
- `open_for_signup` is False: error "Registration is closed for every division."
- Otherwise add the user to `tournament.members`. Success message "You joined <name>."

Always redirect to the tournament page. A GET changes nothing and just redirects.

The code and link views (`join_with_code`, `join_tournament`) don't change. They still let people in even when everything is full (they can follow along, and an admin can add them).

### Tournament page (update)
Under the details card:
- Logged-in non-member, and `open_for_signup`: a "Join this tournament" button (small POST form).
- Logged-in non-member, and not `open_for_signup`: "Registration is closed."
- Member: "You're in this tournament."
- Logged out: "Log in to join this tournament." The link goes to the login page with `?next=` set to this page, so they come back here.

### Division page (update)
Where "Create a team" / "Sign up" shows for members, show this to everyone else (only when the division isn't closed):
- Logged-in non-member: "Join this tournament to sign up." with the same Join button.
- Logged out: "Log in to sign up." with `?next=` set to this division page.

The view passes `user_is_member` already. Logged-out vs logged-in comes from `user.is_authenticated` in the template.

## Tests
- A non-member POSTs to join: becomes a member, gets the success message.
- A GET to join: not a member afterward.
- Logged out POST: redirected to login, not a member.
- A member POSTs again: still one membership, "already in" message.
- Every division full: POST is refused, the tournament page says "Registration is closed" and shows no button.
- A tournament with no divisions: the button shows and joining works.
- The tournament page shows the button to a logged-in non-member, and not to a member or a logged-out visitor.
- The division page shows "Join this tournament to sign up" to a logged-in non-member, and "Create a team" to a member.

## Acceptance tests
- As user1 (not a member), open the tournament: click "Join this tournament", see "You joined ...", open the division, and "Create a team" is there.
- Logged out, open a division: "Log in to sign up". Log in, and you land back on the division.
- Joining with the code still works.
- Fill every division, then as a new user: "Registration is closed", no button.
