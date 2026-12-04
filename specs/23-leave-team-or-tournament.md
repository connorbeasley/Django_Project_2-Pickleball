# 23 - Leave a team or a tournament

## Goal
A player who joined the wrong team, division, or tournament can undo it without asking the director, as long as the schedule isn't built yet. A captain can also remove a partner.

Covers test plan items X1-1 to X1-11 and decision Q26.

## Rules
- **Leave team** (captain, partner, or scramble player), only while `registration_closed(division)` is False:
  - Partner leaves: `partner` becomes empty. The team is "Looking for a partner" again.
  - Captain with a partner leaves: the partner becomes captain and `partner` becomes empty. The team keeps its name and spot.
  - Captain with no partner (or a scramble player) leaves: the team is deleted and the spot opens up.
- **Remove partner** (captain only), same timing: `partner` becomes empty.
- After the schedule is built, both say "The schedule is built, so ask an admin to make changes." and nothing changes.
- **Leave tournament** (members only):
  - Admins can't leave (no button, and the view refuses with "Admins can't leave their own tournament.").
  - A member still on a team in that tournament gets "Leave your team first."
  - Otherwise they're removed from `members`: "You left <name>."
  - Their invites aren't touched.

## Pages (all Pattern 5 POST buttons, login required; a GET just redirects)
- `teams/<int:team_id>/leave/` → `leave_team`. 404 if the user isn't on that team. Redirects to the division.
- `teams/<int:team_id>/remove-partner/` → `remove_partner`. 404 if the user isn't the captain. If there's no partner: "There's no partner to remove." Redirects to the division.
- `tournaments/<int:tournament_id>/leave/` → `leave_tournament`. Redirects to the tournament page.

## helpers.py
`on_team_in_tournament(user, tournament)`: True if the user is captain or partner of any team in any division of the tournament.

## Templates
- `division.html`, doubles teams list: on the user's own team (when not closed), a "Leave team" button. If they're the captain and there's a partner, also "Remove partner". Scramble players list: "Leave" on their own entry.
- `tournament.html` banner: next to "You're in this tournament.", a small "Leave tournament" button for members who aren't admins.

## Tests
- partner leaves
- captain with a partner leaves (the partner becomes captain)
- solo captain leaves (team deleted)
- scramble player leaves
- remove partner
- remove partner with none
- leaving after the schedule is built is refused
- a GET changes nothing
- a stranger gets 404 on leave
- a partner gets 404 on remove partner
- leave tournament: works on no team, refused on a team, refused for an admin, and a waiting invite stays waiting
- the buttons show only to the right people

## Acceptance tests
- As a new user in the Winter Classic: create a team, have a second user join as partner, then leave as captain. The second user is now the captain, looking for a partner.
- Then the second user leaves: the team is gone.
- Sign up for the Winter Classic scramble and leave: you're off the list.
- Leave the Winter Classic once you're on no team: the Join button comes back.
- On the Tuesday League (schedule built), no Leave buttons show.
