# 20 - First and last names

## Goal
Ask for a first and last name when someone registers, and show real names next to usernames so teams read "Pat Smith (player1)" instead of just "player1". Accounts made before this (with no name) still show their username.

Covers test plan items B1, B2, B10, S4 and decision Q6.

## users app
### `users/forms.py` (new)
```python
class RegisterForm(UserCreationForm):
    # Declared here so they're required. Django's User model lets them be blank.
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta(UserCreationForm.Meta):
        fields = ['username', 'first_name', 'last_name']
```
`UserCreationForm` already handles the two password boxes. Listing `first_name` and `last_name` in `Meta.fields` makes `form.save()` store them on the user.

### `users/views.py`
`register` uses `RegisterForm` instead of `UserCreationForm`. Nothing else changes.

## Showing names
New small template `tournaments/templates/tournaments/person.html`, included with `{% include 'tournaments/person.html' with person=team.captain %}`:
- If `person.get_full_name` (Django's built-in "first last") isn't empty: "Pat Smith (player1)".
- Otherwise: "player1".

Used in:
- `division.html` teams list (captain and partner).
- `tournament.html` organizers list.

The navbar keeps the short username.

### Scramble sign-up
When a player (not an admin) signs up for a scramble, the "Your name" box starts filled in with their full name if they have one (`TeamForm(initial={'name': ...})`). They can still change it.

## Demo data
Give the demo accounts names: `director` Dana Hill, `coadmin` Chris Ortiz, `player1` Pat Smith, `player2` Sam Lee. The other accounts stay blank to show the fallback.

## Tests
- Registering with a username, first name, last name, and matching passwords creates the user with those names and logs them in.
- Registering without a first or last name shows an error on that field and creates no user.
- The division page shows "Pat Smith (player1)" for a captain with a name, and just the username for one without.
- The tournament page lists organizers the same way.
- A player's scramble sign-up form starts with their full name.

## Acceptance tests
- Register a new account: the form asks for first and last name, and both are required.
- Tuesday League teams list: "Dink Dynasty: Pat Smith (player1) and Sam Lee (player2)".
- Tournament page organizers: "Dana Hill (director), Chris Ortiz (coadmin)".
- A new account with a name, signing up for the Winter Classic scramble, sees its name already filled in.
