# 24 - Delete a tournament

## Goal
The director can delete a tournament (for example a test event) from the site instead of /admin, after a confirm page that says exactly what will be lost.

Covers test plan items X2-1 to X2-6 and decisions Q27, Q28.

## Who can delete
`can_delete_tournament(user, tournament)` in `helpers.py`: True for the superuser, or for a staff user who is an admin of this tournament. Co-admins who aren't staff can manage the tournament but can't delete it, so a helper can't wipe the director's league.

## Page: `tournaments/<int:tournament_id>/delete/` (`delete_tournament`), login required
- 404 unless `can_delete_tournament`.
- GET: a confirm page.
  - "Delete <name>?"
  - "This removes its N divisions, N teams, and N games. This can't be undone."
  - If any score has been entered, an extra warning line: "Scores have been entered. Standings will be lost."
  - A red "Delete tournament" POST button and Cancel.
- POST: `tournament.delete()`. Everything in it goes too (divisions, teams, games, invites), since every link to Tournament uses `on_delete=models.CASCADE`. Then the message "Deleted <name>." and a redirect to the home page.

## Tournament page
For users who `can_delete_tournament`, the admin tools get a "Delete tournament" button (outline red) that links to the confirm page. The view passes `user_can_delete`.

## Tests
- A GET as the staff admin shows the counts and changes nothing.
- A POST deletes the tournament, its divisions, teams, games, and invites, and redirects home with the message.
- A scored tournament shows the stronger warning. An unscored one doesn't.
- A co-admin who isn't staff gets 404 and no button. A logged-out visitor is sent to login. A staff user who isn't an admin of it gets 404. The superuser can delete.

## Acceptance tests
- As `director`, create a test tournament and click Delete tournament: the confirm page lists the counts. Cancel keeps it. Delete removes it and you're back on the home page.
- As `coadmin`, the Tuesday League has no Delete button, and the delete URL is a 404.
- On the Tuesday League as `director`, the confirm page warns that scores have been entered. (Click Cancel.)
