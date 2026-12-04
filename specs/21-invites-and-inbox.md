# 21 - Invites and the inbox

## Goal
An admin can invite a user to a tournament from inside the app. The invite shows up in that user's Inbox, where they accept or decline it. The navbar shows how many invites are waiting. The join code, join link, and Join button keep working.

Covers test plan items T1 to T17 and decisions Q18 to Q23.

## models.py: `Invite` (add to `specs/01-models.md`)
| Field | Type | Notes |
|---|---|---|
| `tournament` | ForeignKey(Tournament) | `on_delete=models.CASCADE` |
| `user` | ForeignKey(User) | Who is invited. `on_delete=models.CASCADE`, `related_name='invites'` |
| `invited_by` | ForeignKey(User) | `null=True, on_delete=models.SET_NULL, related_name='invites_sent'` |
| `status` | CharField(max_length=10) | choices `('pending', 'Waiting')`, `('accepted', 'Accepted')`, `('declined', 'Declined')`. Default `'pending'` |
| `date_added` | DateTimeField | `auto_now_add=True` |

`__str__`: `f"{self.user} to {self.tournament}"`. Register it in `admin.py`. `makemigrations`, `migrate`.

## helpers.py
- `person_label(user)`: "Pat Smith (player1)", or "player1" with no name. (The same rule as `person.html`, for use in Python.)
- `can_invite(tournament)`: the users who aren't members and don't have a waiting invite, ordered by username. Declined users are included, so they can be invited again.
- `add_member(tournament, user)`: adds them to members and marks any waiting invite to that tournament as accepted. Every way of joining uses it (code, link, Join button, accepting an invite), so an invite never sits in the inbox after someone has already joined.

## forms.py
`InviteForm`, a ModelForm for `Invite` with `fields = ['user']` and the label "Player". The view sets the dropdown's choices to `can_invite(tournament)` and labels each choice with `person_label`.

## Pages
### Invite a player (`tournaments/<int:tournament_id>/invite/`, `invite_player`): admin only
Pattern 2. On a valid POST:
- If this user already has an invite to this tournament (a declined one), set it back to waiting with `invited_by` = the admin. Otherwise save a new invite.
- Message: "Invite sent to Pat Smith (player1)." Redirect to the tournament page.

If nobody is left to invite, the page says "Everyone already has an invite or is in this tournament."

### Inbox (`inbox/`, `inbox`): login required
Lists the user's waiting invites, newest first: the tournament name (link), its date(s), who invited them, and Accept and Decline buttons (small POST forms, Pattern 5). Empty: "No invites right now."

### Accept (`invites/<int:invite_id>/accept/`, `accept_invite`) and Decline (`invites/<int:invite_id>/decline/`, `decline_invite`): POST buttons
- `get_object_or_404(Invite, id=invite_id, user=request.user)`, so someone else's invite is a 404.
- Only on POST. An invite that isn't waiting: "This invite was already answered."
- Accept: `add_member`, then "You joined <name>.", redirect to the tournament page.
- Decline: status declined, "Invite declined.", redirect to the inbox.
- GET: redirect to the inbox, nothing changes.

### Joining (update)
`new_tournament`, `join_with_code`, `join_tournament`, `join` and `add_admin` call `add_member(tournament, user)` instead of `tournament.members.add(user)`.

### Tournament page (update): admin card
- An "Invite a player" button.
- An "Invites" list when there are any: each person (via `person.html`) and the status ("Waiting", "Accepted", "Declined"), newest first.

## Inbox count (the one context processor, CLAUDE.md)
`tournaments/context_processors.py`:
```python
def inbox_count(request):
    # Adds the number of waiting invites to every page, for the "Inbox (2)" link in the navbar.
    if not request.user.is_authenticated:
        return {}
    return {'inbox_count': Invite.objects.filter(user=request.user, status='pending').count()}
```
Add `'tournaments.context_processors.inbox_count'` to `TEMPLATES` in settings. In the navbar, logged-in users get an "Inbox" link with a gold count badge when the count is more than 0.

## Tests
T1 to T17:
- invite a user
- the list leaves out members and anyone with a waiting invite
- re-inviting someone who declined
- a non-admin gets 404, and logged out goes to login
- the inbox lists waiting invites
- accept and decline
- GET changes nothing
- someone else's invite is a 404
- answering twice
- joining with the code clears a waiting invite
- the empty inbox
- the navbar count
- the tournament page invite list
- deleting a tournament deletes its invites

## Acceptance tests
- As `director`, open the Winter Classic and click "Invite a player". Pick Pat Smith (player1): "Invite sent".
- Log in as `player1`: the navbar shows "Inbox 1". The inbox shows the Winter Classic invite from Dana Hill (director). Accept: you're a member and on the tournament page, and the count is gone.
- Invite `player1` to another tournament, decline it, then invite again as director: it shows up again.
- `player1` can't open another user's accept URL (404).
