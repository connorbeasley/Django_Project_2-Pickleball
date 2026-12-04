# 25 - Who entered each score

## Goal
Save who entered (or last changed) each score and show it on the game, so a disputed score can be traced. This matters most when players enter their own scores, since the first score stands.

Covers test plan items X3-1 to X3-6 and decision Q29.

## models.py (add to `specs/01-models.md`)
| Model | Field | Type | Notes |
|---|---|---|---|
| Game | `score_entered_by` | ForeignKey(User) | `null=True, blank=True, on_delete=models.SET_NULL, related_name='games_scored'` |
| ScrambleGame | `score_entered_by` | ForeignKey(User) | `null=True, blank=True, on_delete=models.SET_NULL, related_name='scramble_games_scored'` |

`SET_NULL` keeps the score if that account is deleted. Only "entered by" goes blank. `makemigrations`, then `migrate`. Existing scores get blank.

## Views
- `enter_score` and `enter_scramble_score`: when the score is saved, set `score_entered_by = request.user`. An admin who changes a score replaces the name, so it always shows the last person to change it.
- `forfeit_remaining_games` doesn't set it. A forfeit shows "Forfeit" as today, with no name.

## Templates
Under the score on every game card (court board `doubles_match.html` and `scramble_match.html`, and rounds `round_match.html` and `scramble_round_match.html`), a small muted line, shown to everyone: "Entered by Pat Smith (player1)", using `person.html`. Nothing shows when it's blank (old scores and forfeits).

## Demo data
So the professor can see it without entering scores:
- Tuesday League and Saturday Shootout: every played (non-forfeit) score entered by `director`.
- Friday Scramble (players enter their own scores): games with Pat are entered by `player1`, games with Sam (and not Pat) by `player2`, and the rest by `director`.

Add one line about it to the README.

## Tests
- A player enters a score: `score_entered_by` is the player, and the card shows "Entered by".
- An admin changes it: it's the admin now.
- A scramble score records the player too.
- Dropping a team: the forfeit games have no name.
- An old score with no name: the card shows no "Entered by" and the page doesn't crash.
- Deleting the account that entered a score: the score stays, and `score_entered_by` is empty.

## Acceptance tests
- Tuesday League: played games show "Entered by Dana Hill (director)". Forfeits show none.
- Friday Scramble: Pat's games show "Entered by Pat Smith (player1)".
- Enter a score as an admin on a test game: the card shows your name.
