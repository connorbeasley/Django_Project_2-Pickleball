import datetime
import random
import string

from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone

from .models import Tournament, Team, Game, ScrambleGame, Invite


def is_admin(user, tournament):
    # The site's superuser can manage every tournament.
    if user.is_superuser:
        return True
    # Logged-out users are never admins.
    return user.is_authenticated and tournament.admins.filter(id=user.id).exists()


def is_member(user, tournament):
    # Logged-out users are never members.
    return user.is_authenticated and tournament.members.filter(id=user.id).exists()


def make_join_code():
    # Keep picking random codes until we find one no tournament uses yet.
    letters = string.ascii_uppercase + string.digits
    while True:
        code = ''.join(random.choice(letters) for i in range(6))
        if not Tournament.objects.filter(join_code=code).exists():
            return code


def person_label(user):
    # "Pat Smith (player1)", or just "player1" if they never gave a name.
    full_name = user.get_full_name()
    if full_name:
        return f'{full_name} ({user.username})'
    return user.username


def can_invite(tournament):
    # Users who aren't in the tournament and don't already have a waiting invite to it.
    # (Someone who declined can be invited again.)
    members = tournament.members.values_list('id', flat=True)
    waiting = Invite.objects.filter(tournament=tournament, status='pending').values_list('user', flat=True)
    return User.objects.exclude(id__in=members).exclude(id__in=waiting).order_by('username')


def add_member(tournament, user):
    # Add someone to the tournament, and mark their waiting invite (if any) as accepted.
    tournament.members.add(user)
    Invite.objects.filter(tournament=tournament, user=user, status='pending').update(status='accepted')


def user_team_in_division(user, division):
    # Return the team this user is captain or partner of in this division, or None.
    for team in division.team_set.all():
        if team.captain == user or team.partner == user:
            return team
    return None


def registration_closed(division):
    # Registration closes once the schedule has games (doubles or scramble).
    return division.game_set.exists() or division.scramblegame_set.exists()


def open_for_signup(tournament):
    # True if someone joining now could still sign up somewhere in this tournament.
    divisions = tournament.division_set.all()
    # No divisions yet: people can join and wait for them.
    if not divisions:
        return True
    for division in divisions:
        if not registration_closed(division) and division.team_set.count() < division.max_teams:
            return True
    return False


def round_robin_rounds(teams):
    # Copy the list so we don't change the caller's list.
    items = list(teams)
    # With an odd count, add None as a "bye". Whoever is paired with None sits out that round.
    if len(items) % 2 == 1:
        items.append(None)
    n = len(items)
    rounds = []
    for r in range(n - 1):
        # Pair the list from both ends: first with last, second with second-to-last, ...
        round_pairs = []
        for i in range(n // 2):
            pair = (items[i], items[n - 1 - i])
            # Skip the bye pair.
            if None not in pair:
                round_pairs.append(pair)
        rounds.append(round_pairs)
        # Rotate: keep the first item fixed, move the last item to position 1.
        items = [items[0]] + [items[-1]] + items[1:-1]
    return rounds


def build_schedule(teams, num_weeks, games_per_week):
    # Flatten the rounds into one long list of matchups, in order.
    matchups = []
    for round_pairs in round_robin_rounds(teams):
        matchups.extend(round_pairs)
    games = []
    index = 0
    for week in range(1, num_weeks + 1):
        for game_number in range(1, games_per_week + 1):
            # % wraps back to the start of the list when we run out of matchups.
            team1, team2 = matchups[index % len(matchups)]
            games.append((week, game_number, team1, team2))
            index += 1
    return games


def minutes_of_day(t):
    # 6:15 PM -> 1095 minutes after midnight, so times are easy to compare.
    return t.hour * 60 + t.minute


def add_minutes(t, minutes):
    # Python can't add minutes to a plain time, so attach a date, add, then take the time back.
    start = datetime.datetime.combine(datetime.date.today(), t)
    return (start + datetime.timedelta(minutes=minutes)).time()


def week_of(game):
    # Which week (night) a game is on. A scramble is one night: its division's scramble week.
    if isinstance(game, ScrambleGame):
        return game.division.scramble_week
    return game.week


def people_in(game):
    # Each team (or scramble player) in the game, plus the accounts on them, so a person
    # on teams in two divisions is never booked twice at once.
    if isinstance(game, ScrambleGame):
        teams = [game.a1, game.a2, game.b1, game.b2]
    else:
        teams = [game.team1, game.team2]
    people = set()
    for team in teams:
        people.add(('team', team.id))
        if team.captain_id:
            people.add(('user', team.captain_id))
        if team.partner_id:
            people.add(('user', team.partner_id))
    return people


def booking(game):
    # Everything the double-booking checks need to know about a game that has a court and time.
    start = minutes_of_day(game.start_time)
    return {'game': game, 'start': start, 'end': start + game.division.game_length(),
            'court': game.court, 'people': people_in(game)}


def night_bookings(tournament, week, skip_division=None):
    # Every game on this night of the tournament (doubles and scramble) that has a court and time.
    # skip_division leaves out the division we're about to re-place.
    games = list(Game.objects.filter(division__tournament=tournament, week=week)
                 .exclude(start_time=None).exclude(court=None))
    for game in ScrambleGame.objects.filter(division__tournament=tournament) \
            .exclude(start_time=None).exclude(court=None):
        if week_of(game) == week:
            games.append(game)
    bookings = []
    for game in games:
        if game.division != skip_division:
            bookings.append(booking(game))
    return bookings


def slot_is_free(bookings, court, start, end, people):
    # False if a game at an overlapping time uses this court or has someone from this game.
    # court=None checks only the people.
    for b in bookings:
        # Two games overlap when each one starts before the other one ends.
        if start < b['end'] and b['start'] < end:
            if court is not None and b['court'] == court:
                return False
            if people & b['people']:
                return False
    return True


def place_in_waves(games, bookings, first_time, minutes, num_courts):
    # Each game goes in the earliest wave with a free court where nobody in it is playing.
    # Waves start at first_time and are `minutes` apart. Games must end by midnight.
    # Returns the games that didn't fit (their court and time are cleared).
    first = minutes_of_day(first_time)
    midnight = 24 * 60
    leftovers = []
    for game in games:
        people = people_in(game)
        game.court = None
        game.start_time = None
        wave = 0
        # Stop trying once a game in this wave would run past midnight.
        while game.court is None and first + wave * minutes + minutes <= midnight:
            start = first + wave * minutes
            for court in range(1, num_courts + 1):
                if slot_is_free(bookings, court, start, start + minutes, people):
                    game.court = court
                    game.start_time = add_minutes(first_time, wave * minutes)
                    bookings.append(booking(game))
                    break
            wave += 1
        if game.court is None:
            leftovers.append(game)
    return leftovers


def try_slots(games, bookings, slots, minutes):
    # One pass through the games in this order. Returns (placements, leftovers).
    # Works on a copy of bookings, so a try that loses changes nothing.
    bookings = list(bookings)
    placements = []
    leftovers = []
    for game in games:
        people = people_in(game)
        spot = None
        for start_time, court in slots:
            start = minutes_of_day(start_time)
            if slot_is_free(bookings, court, start, start + minutes, people):
                spot = (start_time, court)
                bookings.append({'game': game, 'start': start, 'end': start + minutes,
                                 'court': court, 'people': people})
                break
        if spot:
            placements.append((game, spot))
        else:
            leftovers.append(game)
    return placements, leftovers


def place_in_slots(games, bookings, slots, minutes):
    # Put games only in the given (start_time, court) slots. If some don't fit, try again
    # starting from the next game in the list, and keep the try that leaves the fewest out.
    best = None
    for i in range(len(games)):
        # Rotate: games[i:] + games[:i] starts the list at game i.
        placements, leftovers = try_slots(games[i:] + games[:i], bookings, slots, minutes)
        if best is None or len(leftovers) < len(best[1]):
            best = (placements, leftovers)
        if not leftovers:
            break
    if best is None:
        return []
    placements, leftovers = best
    for game, (start_time, court) in placements:
        game.start_time = start_time
        game.court = court
        bookings.append(booking(game))
    # Games that didn't fit go under "Needs a court and time".
    for game in leftovers:
        game.start_time = None
        game.court = None
    return leftovers


def same_game(a, b):
    # True if a and b are the same row (a Game and a ScrambleGame can share an id).
    return type(a) == type(b) and a.id == b.id


def court_conflict(game, court, start_time):
    # Return another game that night (any division, doubles or scramble) on this court at an
    # overlapping time, or None.
    start = minutes_of_day(start_time)
    end = start + game.division.game_length()
    for b in night_bookings(game.division.tournament, week_of(game)):
        if same_game(b['game'], game):
            continue
        if b['court'] == court and start < b['end'] and b['start'] < end:
            return b['game']
    return None


def people_conflict(game, start_time):
    # Return another game that night at an overlapping time with someone from this game, or None.
    start = minutes_of_day(start_time)
    end = start + game.division.game_length()
    people = people_in(game)
    for b in night_bookings(game.division.tournament, week_of(game)):
        if same_game(b['game'], game):
            continue
        if people & b['people'] and start < b['end'] and b['start'] < end:
            return b['game']
    return None


def schedule_problem(game, court, start_time):
    # What's wrong with putting this game on this court at this time, or None if it's fine.
    num_courts = game.division.tournament.num_courts
    if court is not None and (court < 1 or court > num_courts):
        return f'This tournament only has {num_courts} courts.'
    # With no time there's nothing to clash with.
    if start_time is None:
        return None
    if court is not None:
        other = court_conflict(game, court, start_time)
        if other:
            return (f'Court {court} is already used by {other.division} from '
                    f'{format_time(other.start_time)} ({other.division.game_length()} minute games).')
    other = people_conflict(game, start_time)
    if other:
        return f'Someone in this game is already playing at {format_time(other.start_time)} ({other}).'
    return None


def games_by_night(division):
    # This division's games grouped by night, like {1: [games], 2: [games]}. A scramble is one night.
    if division.format == 'scramble':
        games = division.scramblegame_set.order_by('round_number', 'game_number')
    else:
        games = division.game_set.order_by('week', 'game_number')
    nights = {}
    for game in games:
        week = week_of(game)
        if week not in nights:
            nights[week] = []
        nights[week].append(game)
    return nights


def assign_courts(games, bookings, num_courts):
    # Keep each game's time and give it the lowest court that's free then.
    # Returns how many games had no free court (their court is cleared).
    no_court = 0
    # Earliest games pick their courts first. key= tells sorted what to compare.
    for game in sorted(games, key=lambda game: game.start_time):
        start = minutes_of_day(game.start_time)
        end = start + game.division.game_length()
        game.court = None
        for court in range(1, num_courts + 1):
            if slot_is_free(bookings, court, start, end, set()):
                game.court = court
                bookings.append(booking(game))
                break
        if game.court is None:
            no_court += 1
    return no_court


def night_title(tournament, week):
    # "Sat, Nov 21" for a one-night event, "Week 2 · Tue, Nov 10" for a league.
    day = tournament.week_date(week)
    # str(day.day) gives "3", not "03".
    date = day.strftime('%a, %b ') + str(day.day)
    if tournament.num_weeks == 1:
        return date
    return f'Week {week} · {date}'


def format_time(t):
    # 18:00 -> "6:00 PM" (lstrip removes the leading zero from "06").
    return t.strftime('%I:%M %p').lstrip('0')


def scores_entered(division):
    # True if any game in this division (doubles or scramble) has a score.
    # team1_score__isnull=False means "team1_score is not empty".
    if division.game_set.filter(team1_score__isnull=False).exists():
        return True
    return division.scramblegame_set.filter(a_score__isnull=False).exists()


def can_enter_score(user, game):
    tournament = game.division.tournament
    if is_admin(user, tournament):
        return True
    # Logged-out users can't enter scores.
    if not user.is_authenticated:
        return False
    # Players only when the admin allows it, and only the first score (it then stands).
    if not tournament.players_enter_scores or game.team1_score is not None:
        return False
    # Players can't enter a score before the game's date.
    if timezone.localdate() < game.date():
        return False
    players = [game.team1.captain, game.team1.partner, game.team2.captain, game.team2.partner]
    return user in players


def standings(division):
    # One row per team (dropped teams too), keyed by team id while we count.
    rows = {}
    for team in division.team_set.all():
        rows[team.id] = {'team': team, 'played': 0, 'wins': 0, 'losses': 0, 'points': 0,
                         'allowed': 0}

    # Only games with both scores count.
    games = division.game_set.filter(team1_score__isnull=False, team2_score__isnull=False)
    for game in games:
        row1 = rows[game.team1.id]
        row2 = rows[game.team2.id]
        row1['played'] += 1
        row2['played'] += 1
        # A forfeit counts as a win or loss, but its 11 - 0 score adds no points.
        if not game.forfeit:
            row1['points'] += game.team1_score
            row2['points'] += game.team2_score
            # Points allowed are the other team's points.
            row1['allowed'] += game.team2_score
            row2['allowed'] += game.team1_score
        winner = game.winner()
        if winner == game.team1:
            row1['wins'] += 1
            row2['losses'] += 1
        elif winner == game.team2:
            row2['wins'] += 1
            row1['losses'] += 1

    return rank_rows(list(rows.values()), division.tournament.ranking_method)


def win_pct(row):
    # Wins divided by games played. A team with no games counts as 0.
    if row['played'] == 0:
        return 0
    return row['wins'] / row['played']


def rank_rows(rows, ranking_method):
    # Fill in +/- and win %, then sort the rows into standings order.
    for row in rows:
        # Point differential (+/-): points scored minus points allowed.
        row['diff'] = row['points'] - row['allowed']
        row['pct'] = win_pct(row)
        # Shown like a sports table: .667, .500, .000 (lstrip drops the leading 0), and 1.000.
        if row['pct'] == 1:
            row['pct_display'] = '1.000'
        else:
            row['pct_display'] = f"{row['pct']:.3f}".lstrip('0')
    # Dropped teams always go last: False sorts before True.
    # A minus sign puts the biggest number first. Name is last, A to Z.
    if ranking_method == 'points':
        # Points, then +/-, then win %, then name.
        return sorted(rows, key=lambda row: (row['team'].dropped, -row['points'], -row['diff'],
                                             -row['pct'], row['team'].name))
    # Win %, then points, then +/-, then name.
    return sorted(rows, key=lambda row: (row['team'].dropped, -row['pct'], -row['points'],
                                         -row['diff'], row['team'].name))


def forfeit_remaining_games(team):
    # Every unplayed game for this team becomes a win for the opponent, by the division's
    # points to win to 0 (for example 11 - 0).
    target = team.division.target_points()
    changed = 0
    # Two queries keep it readable: games where the team is listed first, then second.
    for game in team.division.game_set.filter(team1=team, team1_score__isnull=True):
        game.team1_score = 0
        game.team2_score = target
        game.forfeit = True
        game.save()
        changed += 1
    for game in team.division.game_set.filter(team2=team, team1_score__isnull=True):
        game.team1_score = target
        game.team2_score = 0
        game.forfeit = True
        game.save()
        changed += 1
    return changed


def build_scramble(players):
    # Each round robin "pair" is two partners. Every round gives every player one partner.
    games = []
    round_number = 1
    for round_pairs in round_robin_rounds(players):
        # Take the partner pairs two at a time: pair 1 plays pair 2, pair 3 plays pair 4, ...
        game_number = 1
        for i in range(0, len(round_pairs), 2):
            a1, a2 = round_pairs[i]
            b1, b2 = round_pairs[i + 1]
            games.append((round_number, game_number, a1, a2, b1, b2))
            game_number += 1
        round_number += 1
    return games


def can_enter_scramble_score(user, game):
    tournament = game.division.tournament
    if is_admin(user, tournament):
        return True
    # Logged-out users can't enter scores.
    if not user.is_authenticated:
        return False
    # Players only when the admin allows it, and only the first score (it then stands).
    if not tournament.players_enter_scores or game.a_score is not None:
        return False
    # Players can't enter a score before the game's date.
    if timezone.localdate() < game.date():
        return False
    players = [game.a1.captain, game.a2.captain, game.b1.captain, game.b2.captain]
    return user in players


def scramble_standings(division):
    # One row per player, keyed by the player's Team id while we count.
    rows = {}
    for player in division.team_set.all():
        rows[player.id] = {'team': player, 'played': 0, 'wins': 0, 'losses': 0, 'points': 0,
                           'allowed': 0}

    games = division.scramblegame_set.filter(a_score__isnull=False, b_score__isnull=False)
    for game in games:
        side_a = [rows[game.a1.id], rows[game.a2.id]]
        side_b = [rows[game.b1.id], rows[game.b2.id]]
        winner = game.winning_side()
        # Each player gets their side's score as points, and the other side's as allowed.
        for row in side_a:
            row['played'] += 1
            row['points'] += game.a_score
            row['allowed'] += game.b_score
            if winner == 'a':
                row['wins'] += 1
            elif winner == 'b':
                row['losses'] += 1
        for row in side_b:
            row['played'] += 1
            row['points'] += game.b_score
            row['allowed'] += game.a_score
            if winner == 'b':
                row['wins'] += 1
            elif winner == 'a':
                row['losses'] += 1

    return rank_rows(list(rows.values()), division.tournament.ranking_method)


def score_problem(division, score1, score2):
    # Return what's wrong with a final score, or None if it's possible.
    target = division.target_points()
    high = max(score1, score2)
    low = min(score1, score2)
    if high < target:
        return f'The winner needs at least {target} points.'
    if division.needs_win_by_two():
        if high - low < 2:
            return 'The winner has to win by 2.'
        # Past the target, the game ends as soon as someone leads by 2.
        if high > target and high - low != 2:
            return f'After {target} points, a game ends as soon as someone leads by 2.'
    elif high != target:
        return f'Games end at {target} points.'
    return None


def schedule_rounds(games):
    # Group one night's games into bracket-style rounds: scramble by round number,
    # doubles by start time. Doubles games with no time yet go last under "No time yet".
    groups = {}     # round number (scramble) or start time (doubles) -> list of games
    untimed = []
    for game in games:
        if isinstance(game, ScrambleGame):
            key = game.round_number
        elif game.start_time is None:
            untimed.append(game)
            continue
        else:
            key = game.start_time
        if key not in groups:
            groups[key] = []
        groups[key].append(game)

    rounds = []
    for number, key in enumerate(sorted(groups), start=1):
        # Courts in order inside a round. Games with no court yet go last (99 sorts after any court).
        round_games = sorted(groups[key], key=lambda game: game.court or 99)
        times = [game.start_time for game in round_games if game.start_time is not None]
        rounds.append({'title': f'Round {number}', 'time': min(times) if times else None,
                       'games': round_games})
    if untimed:
        rounds.append({'title': 'No time yet', 'time': None, 'games': untimed})
    return rounds


def court_board(games, num_courts):
    # Lay out one night's games as a grid: one row per start time, one column per court in use.
    unplaced = []   # games still missing a time or a court
    placed = []
    for game in games:
        if game.start_time is None or game.court is None or game.court < 1 or game.court > num_courts:
            unplaced.append(game)
        else:
            placed.append(game)
    # Only courts that have a game get a column. set() drops repeats, sorted() puts them in order.
    courts = sorted(set(game.court for game in placed))
    rows = {}       # start time -> one cell per court (a game, or None for an open court)
    for game in placed:
        if game.start_time not in rows:
            rows[game.start_time] = [None] * len(courts)
        cells = rows[game.start_time]
        # The column for this court, for example courts [1, 3] puts court 3 in position 1.
        column = courts.index(game.court)
        if cells[column] is None:
            cells[column] = game
        else:
            # Two games in one cell: show it below instead of hiding it.
            unplaced.append(game)
    board_rows = []
    for time in sorted(rows):
        board_rows.append({'time': time, 'cells': rows[time]})
    return {'courts': courts, 'rows': board_rows, 'unplaced': unplaced}


def games_for_user(user):
    # Every game this user plays in (doubles and scramble), split into (upcoming, played).
    # Q(...) | Q(...) means "or" in a filter.
    teams = Team.objects.filter(Q(captain=user) | Q(partner=user))
    games = []
    for game in Game.objects.filter(Q(team1__in=teams) | Q(team2__in=teams)):
        game.kind = 'doubles'
        game.scored = game.team1_score is not None
        game.can_score = can_enter_score(user, game)
        games.append(game)
    scramble_games = ScrambleGame.objects.filter(Q(a1__in=teams) | Q(a2__in=teams) |
                                                 Q(b1__in=teams) | Q(b2__in=teams))
    for game in scramble_games:
        game.kind = 'scramble'
        game.scored = game.a_score is not None
        game.can_score = can_enter_scramble_score(user, game)
        games.append(game)
    # Sort by date, then time. Games with no time yet go last in their day.
    games.sort(key=lambda game: (game.date(), game.start_time or datetime.time.max))
    upcoming = [game for game in games if not game.scored]
    played = [game for game in games if game.scored]
    # Most recent first.
    played.reverse()
    return upcoming, played


def games_per_team(teams, num_weeks, games_per_week):
    # The fewest and most games any team plays in one night, using the schedule a build would make.
    counts = {}
    for week in range(1, num_weeks + 1):
        for team in teams:
            counts[(week, team.id)] = 0
    for week, number, team1, team2 in build_schedule(teams, num_weeks, games_per_week):
        counts[(week, team1.id)] += 1
        counts[(week, team2.id)] += 1
    return min(counts.values()), max(counts.values())


def schedule_preview(division):
    # What "Build schedule" would make, for the note in the admin tools. None if it can't build yet.
    # Teams in id order, the same as generate_schedule, so the preview matches the real build.
    teams = list(division.team_set.filter(dropped=False).order_by('id'))
    n = len(teams)
    if division.format == 'scramble' or n < 2:
        return None
    pairs = n * (n - 1) // 2
    most = pairs * division.max_meetings_per_night
    num_weeks = division.tournament.num_weeks
    preview = {'games': division.games_per_week, 'total': division.games_per_week * num_weeks,
               'full_round_robin': pairs, 'most': most, 'too_many': division.games_per_week > most}
    if not preview['too_many']:
        preview['low'], preview['high'] = games_per_team(teams, num_weeks, division.games_per_week)
    return preview


def on_team_in_tournament(user, tournament):
    # True if the user is captain or partner of any team in this tournament.
    return Team.objects.filter(division__tournament=tournament).filter(
        Q(captain=user) | Q(partner=user)).exists()


def can_delete_tournament(user, tournament):
    # The superuser, or a staff user who runs this tournament. Non-staff co-admins can't.
    if user.is_superuser:
        return True
    return user.is_authenticated and user.is_staff and is_admin(user, tournament)


def tournament_has_scores(tournament):
    # True if any division in the tournament has a score entered.
    for division in tournament.division_set.all():
        if scores_entered(division):
            return True
    return False
