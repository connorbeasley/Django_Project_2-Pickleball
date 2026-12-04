# 14 - Deploy safety and form checks

## Goal
Make the live site safe to hand in. Turn off debug mode in production, show friendly error pages, make logout POST-only, remove the password reset pages (no email is set up), and stop forms from accepting numbers that make no sense (0 courts, 0 weeks, and so on).

Covers test plan items A1 to A5, B4 to B6, D4, D5, D7, D8, G2 to G5, and the Q9 labels.

## settings.py
- `import os` at the top.
- Render sets an environment variable called `RENDER` on its servers. Use it to tell production from my laptop:
  - `DEBUG = 'RENDER' not in os.environ` (on locally, off on Render).
  - `SECRET_KEY = os.environ.get('SECRET_KEY', '<the current dev key>')`. On Render, I set `SECRET_KEY` in the dashboard to a new random value.
- Only when `DEBUG` is off: `SESSION_COOKIE_SECURE = True`, `CSRF_COOKIE_SECURE = True`, `SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')`.
- `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` stay as they are.
- /admin will be unstyled on Render (Render doesn't serve static files). That's accepted.

## Error pages
- `tournaments/templates/404.html`: extends `tournaments/base.html`. "Page not found." and a link home.
- `tournaments/templates/500.html`: a standalone page (it doesn't extend base, because Django renders it with no request info). "Something went wrong." and a link home.
- Django only uses these when `DEBUG` is off.

## users app
Replace `include('django.contrib.auth.urls')` with only the two pages we use:
- `login/`: Django's built-in login view (`auth_views.LoginView`), same as the include used. Name `login`.
- `logout/`: a new function view `log_out` in `users/views.py`. On POST it logs out and shows `registration/logged_out.html`. On GET it just redirects home without logging out (same idea as Pattern 5).
- The password reset and password change pages go away (404).

## Number checks (models.py)
Use `MinValueValidator` on the model fields, so the checks apply in our forms and in /admin. This changes no columns, but `makemigrations` makes a small migration that must be committed.

| Model | Field | Minimum |
|---|---|---|
| Tournament | `num_weeks`, `num_courts`, `game_minutes`, `points_to_win` | 1 |
| Division | `max_teams` | 2 |
| Division | `games_per_week` | 1 |
| Division | `game_minutes`, `points_to_win` (both optional) | 1 when filled in |

`Division.clean()`: if `format` is scramble and `max_teams` doesn't divide by 4, raise a `ValidationError` on `max_teams`: "A scramble needs 4, 8, 12... players."

## forms.py
In `DivisionForm` labels, add "(not used for scramble)" to `games_per_week` and `max_meetings_per_night`.

## README
Under "How to run it locally", add one line: production reads `SECRET_KEY` from Render's settings, and debug mode is off on Render.

## Tests (`tournaments/tests.py` and `users/tests.py`)
- An unknown URL returns 404 and shows "Page not found" (Django tests run with DEBUG off).
- GET `/users/logout/` while logged in: still logged in. POST: logged out.
- `/users/password_reset/` and `/users/password_change/` return 404.
- `TournamentForm` refuses 0 weeks, 0 courts, 0 game minutes, and 0 points to win, and accepts a normal tournament.
- `DivisionForm` refuses max teams 1, games per night 0, and a scramble with 10 players, and accepts a scramble with 8.

## Acceptance tests
- `python manage.py test` passes.
- Locally, everything works as before (DEBUG still on).
- `python manage.py check --deploy` run with `RENDER=1` set shows no errors. The warnings left are listed in the README.
- On the live site after deploy: `/does-not-exist/` shows the custom page with no URL list, styling still loads, logging in and out works, and `/users/password_reset/` is a 404.
- Creating a tournament with 0 courts shows a form error instead of saving.
