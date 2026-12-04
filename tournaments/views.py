from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import Http404
from django.urls import reverse

from .models import *
from .forms import *
from .helpers import *


def index(request):
    # In progress first, then upcoming (soonest first), then finished (most recent first).
    tournaments = Tournament.objects.order_by('start_date')
    in_progress = [t for t in tournaments if t.status() == 'In progress']
    upcoming = [t for t in tournaments if t.status() == 'Upcoming']
    finished = [t for t in tournaments if t.status() == 'Finished']
    finished.reverse()
    context = {'tournaments': in_progress + upcoming + finished}
    return render(request, 'tournaments/index.html', context)


@login_required
def new_tournament(request):
    # Only staff (the director and her helpers) can create tournaments.
    if not request.user.is_staff:
        raise Http404

    if request.method != 'POST':
        # GET: show an empty form
        form = TournamentForm()
    else:
        # POST: save what the user typed
        form = TournamentForm(data=request.POST)
        if form.is_valid():
            # commit=False lets us fill in the join code, which the user doesn't type
            new_tournament = form.save(commit=False)
            new_tournament.join_code = make_join_code()
            new_tournament.save()
            # Many-to-many fields can only be added to after the first save.
            new_tournament.admins.add(request.user)
            add_member(new_tournament, request.user)
            return redirect('tournaments:tournament', tournament_id=new_tournament.id)

    context = {'form': form}
    return render(request, 'tournaments/new_tournament.html', context)


def tournament(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    divisions = tournament.division_set.all()
    admins = tournament.admins.order_by('username')
    # Only admins see the join code and the "Add an admin" link.
    user_is_admin = is_admin(request.user, tournament)
    # The full link (with http://...) that the director can text or email.
    join_link = request.build_absolute_uri(
        reverse('tournaments:join_tournament', args=[tournament.join_code]))
    context = {'tournament': tournament, 'divisions': divisions, 'admins': admins,
               'user_is_admin': user_is_admin, 'join_link': join_link,
               'user_is_member': is_member(request.user, tournament),
               'open_signup': open_for_signup(tournament),
               # Only admins see this list (the template checks user_is_admin).
               'invites': tournament.invite_set.order_by('-date_added'),
               'user_can_delete': can_delete_tournament(request.user, tournament)}
    return render(request, 'tournaments/tournament.html', context)


@login_required
def invite_player(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    if not is_admin(request.user, tournament):
        raise Http404

    if request.method != 'POST':
        # GET: show an empty form
        form = InviteForm()
    else:
        # POST: read who the admin picked
        form = InviteForm(data=request.POST)
    # The dropdown only lists people who can be invited, labeled like "Pat Smith (player1)".
    form.fields['user'].queryset = can_invite(tournament)
    form.fields['user'].label_from_instance = person_label

    if request.method == 'POST' and form.is_valid():
        user = form.cleaned_data['user']
        # Someone who declined before already has an invite.
        # Make it wait again instead of adding a second one.
        invite = Invite.objects.filter(tournament=tournament, user=user).first()
        if invite:
            invite.status = 'pending'
            invite.invited_by = request.user
            invite.save()
        else:
            Invite.objects.create(tournament=tournament, user=user, invited_by=request.user)
        messages.success(request, f'Invite sent to {person_label(user)}.')
        return redirect('tournaments:tournament', tournament_id=tournament.id)

    context = {'tournament': tournament, 'form': form,
               'nobody_left': not can_invite(tournament).exists()}
    return render(request, 'tournaments/invite_player.html', context)


@login_required
def my_games(request):
    # Every game this player is in, across all tournaments.
    upcoming, played = games_for_user(request.user)
    context = {'upcoming': upcoming, 'played': played}
    return render(request, 'tournaments/my_games.html', context)


@login_required
def inbox(request):
    # This user's waiting invites, newest first.
    invites = request.user.invites.filter(status='pending').order_by('-date_added')
    context = {'invites': invites}
    return render(request, 'tournaments/inbox.html', context)


@login_required
def accept_invite(request, invite_id):
    # user=request.user means someone else's invite is "not found".
    invite = get_object_or_404(Invite, id=invite_id, user=request.user)
    if request.method == 'POST':
        if invite.status != 'pending':
            messages.error(request, 'This invite was already answered.')
        else:
            add_member(invite.tournament, request.user)
            messages.success(request, f'You joined {invite.tournament.name}.')
            return redirect('tournaments:tournament', tournament_id=invite.tournament.id)
    return redirect('tournaments:inbox')


@login_required
def decline_invite(request, invite_id):
    invite = get_object_or_404(Invite, id=invite_id, user=request.user)
    if request.method == 'POST':
        if invite.status != 'pending':
            messages.error(request, 'This invite was already answered.')
        else:
            invite.status = 'declined'
            invite.save()
            messages.success(request, 'Invite declined.')
    return redirect('tournaments:inbox')


@login_required
def join(request, tournament_id):
    # Anyone logged in can join. The join code and link are just other ways in.
    tournament = get_object_or_404(Tournament, id=tournament_id)
    if request.method == 'POST':
        if is_member(request.user, tournament):
            messages.info(request, "You're already in this tournament.")
        elif not open_for_signup(tournament):
            messages.error(request, 'Registration is closed for every division.')
        else:
            add_member(tournament, request.user)
            messages.success(request, f'You joined {tournament.name}.')
    return redirect('tournaments:tournament', tournament_id=tournament.id)


@login_required
def add_admin(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    if not is_admin(request.user, tournament):
        raise Http404

    if request.method != 'POST':
        # GET: show an empty form
        form = AddAdminForm()
    else:
        # POST: look up the username they typed
        form = AddAdminForm(data=request.POST)
        if form.is_valid():
            # .first() gives None instead of crashing when no user matches
            user = User.objects.filter(username=form.cleaned_data['username']).first()
            if user is None:
                form.add_error('username', 'No user with that username.')
            elif tournament.admins.filter(id=user.id).exists():
                form.add_error('username', f'{person_label(user)} is already an admin.')
            else:
                tournament.admins.add(user)
                add_member(tournament, user)
                messages.success(request, f'{user.username} is now an admin.')
                return redirect('tournaments:tournament', tournament_id=tournament.id)

    context = {'tournament': tournament, 'form': form}
    return render(request, 'tournaments/add_admin.html', context)


@login_required
def new_division(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    if not is_admin(request.user, tournament):
        raise Http404

    if request.method != 'POST':
        # GET: show an empty form
        form = DivisionForm()
    else:
        # POST: save what the user typed
        form = DivisionForm(data=request.POST)
        if form.is_valid():
            # commit=False lets us fill in fields the user doesn't type
            new_division = form.save(commit=False)
            new_division.tournament = tournament
            # The form doesn't know the tournament, so check the scramble week here.
            if new_division.format == 'scramble' and new_division.scramble_week > tournament.num_weeks:
                form.add_error('scramble_week', f'This tournament only has {tournament.num_weeks} weeks.')
            else:
                new_division.save()
                return redirect('tournaments:tournament', tournament_id=tournament.id)

    context = {'tournament': tournament, 'form': form}
    return render(request, 'tournaments/new_division.html', context)


def division(request, division_id):
    # get_object_or_404 shows a "not found" page for a bad id instead of crashing.
    division = get_object_or_404(Division, id=division_id)
    teams = division.team_set.order_by('name')
    tournament = division.tournament
    num_courts = tournament.num_courts
    if division.format == 'scramble':
        standings_rows = scramble_standings(division)
    else:
        standings_rows = standings(division)
    # Each team's seed is its place in the standings, like {team id: 1, ...}.
    seeds = {}
    for number, row in enumerate(standings_rows, start=1):
        seeds[row['team'].id] = number

    # Build one court board (and one set of rounds) per night: each week for doubles,
    # the whole night for scramble.
    boards = []
    if division.format == 'scramble':
        games = list(division.scramblegame_set.order_by('round_number', 'game_number'))
        for game in games:
            # Extra attributes the template can read (it can't call functions with arguments).
            game.can_score = can_enter_scramble_score(request.user, game)
            game.seed_a1 = seeds[game.a1.id]
            game.seed_a2 = seeds[game.a2.id]
            game.seed_b1 = seeds[game.b1.id]
            game.seed_b2 = seeds[game.b2.id]
        if games:
            boards.append({'title': night_title(tournament, division.scramble_week),
                           'board': court_board(games, num_courts),
                           'rounds': schedule_rounds(games)})
    else:
        games = list(division.game_set.order_by('week', 'game_number'))
        for game in games:
            # Extra attributes the template can read (it can't call functions with arguments).
            game.can_score = can_enter_score(request.user, game)
            game.seed1 = seeds[game.team1.id]
            game.seed2 = seeds[game.team2.id]
        for week in range(1, tournament.num_weeks + 1):
            week_games = [game for game in games if game.week == week]
            if week_games:
                boards.append({'title': night_title(tournament, week),
                               'board': court_board(week_games, num_courts),
                               'rounds': schedule_rounds(week_games)})
    # ?view=rounds in the URL shows the bracket-style rounds. Anything else shows the court board.
    view = 'board'
    if request.GET.get('view') == 'rounds':
        view = 'rounds'
    context = {
        'view': view,
        # The night a scramble is played (the template can't call week_date with an argument).
        'scramble_date': tournament.week_date(division.scramble_week),
        'division': division,
        'teams': teams,
        'user_is_admin': is_admin(request.user, tournament),
        'user_is_member': is_member(request.user, tournament),
        'user_team': user_team_in_division(request.user, division),
        'closed': registration_closed(division),
        'boards': boards,
        'has_games': len(games) > 0,
        # What "Build schedule" would make (shown to admins). None for scramble or under 2 teams.
        'preview': schedule_preview(division),
        'standings_rows': standings_rows,
    }
    return render(request, 'tournaments/division.html', context)


@login_required
def join_with_code(request):
    if request.method != 'POST':
        # GET: show an empty form
        form = JoinCodeForm()
    else:
        # POST: look up the code they typed
        form = JoinCodeForm(data=request.POST)
        if form.is_valid():
            # Codes are stored in uppercase, so "abc123" still works.
            code = form.cleaned_data['code'].upper()
            tournament = Tournament.objects.filter(join_code=code).first()
            if tournament is None:
                form.add_error('code', "That code doesn't match any tournament.")
            else:
                add_member(tournament, request.user)
                messages.success(request, f'You joined {tournament.name}.')
                return redirect('tournaments:tournament', tournament_id=tournament.id)

    context = {'form': form}
    return render(request, 'tournaments/join_with_code.html', context)


@login_required
def join_tournament(request, code):
    # This is the link the director texts or emails.
    tournament = get_object_or_404(Tournament, join_code=code.upper())
    add_member(tournament, request.user)
    messages.success(request, f'You joined {tournament.name}.')
    return redirect('tournaments:tournament', tournament_id=tournament.id)


@login_required
def new_team(request, division_id):
    division = get_object_or_404(Division, id=division_id)
    user_is_admin = is_admin(request.user, division.tournament)
    if not user_is_admin and not is_member(request.user, division.tournament):
        raise Http404

    # Refuse when the team can't be added, and explain why.
    # Once the schedule is built, only admins can add teams, and only until scores are entered.
    if registration_closed(division) and not user_is_admin:
        messages.error(request, 'Registration is closed.')
        return redirect('tournaments:division', division_id=division.id)
    if scores_entered(division):
        messages.error(request, 'Scores have been entered, so no more teams can be added.')
        return redirect('tournaments:division', division_id=division.id)
    if division.team_set.count() >= division.max_teams:
        # Admins get a chance to raise the limit instead of a dead end.
        if user_is_admin:
            messages.info(request, 'This division is full. Raise max teams to add another team.')
            return redirect('tournaments:edit_max_teams', division_id=division.id)
        messages.error(request, 'This division is full.')
        return redirect('tournaments:division', division_id=division.id)
    if not user_is_admin and user_team_in_division(request.user, division):
        messages.error(request, "You're already on a team in this division.")
        return redirect('tournaments:division', division_id=division.id)

    if request.method != 'POST':
        if division.format == 'scramble' and not user_is_admin:
            # A player signing up alone: start the box with their real name. They can change it.
            form = TeamForm(initial={'name': request.user.get_full_name()})
        else:
            # GET: show an empty form
            form = TeamForm()
    else:
        # POST: save what the user typed
        form = TeamForm(data=request.POST)
        if form.is_valid():
            # name__iexact matches the name ignoring capitals, so "net ninjas" = "Net Ninjas".
            if division.team_set.filter(name__iexact=form.cleaned_data['name']).exists():
                if division.format == 'scramble':
                    form.add_error('name', 'A player with that name is already signed up.')
                else:
                    form.add_error('name', 'A team with that name already exists in this division.')
            else:
                new_team = form.save(commit=False)
                new_team.division = division
                # An admin is typing in someone else's team, so only players become captain.
                if not user_is_admin:
                    new_team.captain = request.user
                new_team.save()
                # A team added after the schedule was built has no games yet.
                if registration_closed(division):
                    messages.info(request, 'Team added. Rebuild the schedule to give them games.')
                return redirect('tournaments:division', division_id=division.id)

    # In a scramble each "team" is one player, so ask for a name instead.
    if division.format == 'scramble':
        if user_is_admin:
            form.fields['name'].label = 'Player name'
        else:
            form.fields['name'].label = 'Your name'
    context = {'division': division, 'form': form}
    return render(request, 'tournaments/new_team.html', context)


@login_required
def join_team(request, team_id):
    team = get_object_or_404(Team, id=team_id)
    division = team.division
    if request.method == 'POST':
        if division.format == 'scramble':
            messages.error(request, 'Scramble players sign up alone.')
        elif not is_member(request.user, division.tournament):
            messages.error(request, 'Join the tournament first.')
        elif registration_closed(division):
            messages.error(request, 'Registration is closed.')
        elif user_team_in_division(request.user, division):
            messages.error(request, "You're already on a team in this division.")
        # Only a team with a captain and no partner is looking for a partner.
        elif team.captain is None or team.partner is not None:
            messages.error(request, "This team isn't looking for a partner.")
        else:
            team.partner = request.user
            team.save()
            messages.success(request, f'You joined {team.name}.')
    return redirect('tournaments:division', division_id=division.id)


@login_required
def edit_max_teams(request, division_id):
    division = get_object_or_404(Division, id=division_id)
    # Any admin of this tournament can raise a division's team limit.
    if not is_admin(request.user, division.tournament):
        raise Http404
    # Once scores are in, no more teams can join, so a higher limit wouldn't help.
    if scores_entered(division):
        messages.error(request, 'Scores have been entered, so no more teams can be added.')
        return redirect('tournaments:division', division_id=division.id)
    team_count = division.team_set.count()

    if request.method != 'POST':
        # GET: show the form filled in with the current max
        form = MaxTeamsForm(instance=division)
    else:
        # POST: save the new max over the same division
        form = MaxTeamsForm(instance=division, data=request.POST)
        if form.is_valid():
            if form.cleaned_data['max_teams'] <= team_count:
                form.add_error('max_teams',
                               f'Set it higher than the {team_count} teams already signed up.')
            else:
                form.save()
                messages.success(request, f'Max teams is now {division.max_teams}.')
                # Go straight to adding the team they wanted to add.
                return redirect('tournaments:new_team', division_id=division.id)

    context = {'division': division, 'form': form, 'team_count': team_count}
    return render(request, 'tournaments/edit_max_teams.html', context)


@login_required
def generate_schedule(request, division_id):
    division = get_object_or_404(Division, id=division_id)
    if not is_admin(request.user, division.tournament):
        raise Http404
    if request.method == 'POST':
        if scores_entered(division):
            messages.error(request, "Scores have been entered, so the schedule can't be rebuilt.")
            return redirect('tournaments:division', division_id=division.id)
        if division.format == 'scramble':
            return generate_scramble(request, division)
        teams = division.team_set.filter(dropped=False).order_by('id')
        n = teams.count()
        if n < 2:
            messages.error(request, 'Add at least 2 teams first.')
            return redirect('tournaments:division', division_id=division.id)
        # Each pair can meet at most max_meetings_per_night times in one night.
        pairs = n * (n - 1) // 2
        max_games = pairs * division.max_meetings_per_night
        if division.games_per_week > max_games:
            messages.error(request, f'With {n} teams, each night can have at most {max_games} games.')
            return redirect('tournaments:division', division_id=division.id)

        # Start fresh, then save one Game for each scheduled matchup.
        division.game_set.all().delete()
        schedule = build_schedule(teams, division.tournament.num_weeks, division.games_per_week)
        for week, game_number, team1, team2 in schedule:
            Game.objects.create(division=division, week=week, game_number=game_number,
                                team1=team1, team2=team2)
        if len(schedule) == 1:
            messages.success(request, 'Schedule created: 1 game.')
        else:
            messages.success(request, f'Schedule created: {len(schedule)} games.')
        return redirect('tournaments:division', division_id=division.id)

    # GET: rebuilding wipes every game and its time and court, so ask first.
    game_count = division.game_set.count() + division.scramblegame_set.count()
    if game_count > 0:
        context = {'division': division, 'game_count': game_count}
        return render(request, 'tournaments/confirm_rebuild.html', context)
    return redirect('tournaments:division', division_id=division.id)


def generate_scramble(request, division):
    # Not a page of its own: generate_schedule calls this for scramble divisions
    # after it has already checked the admin and the request method.
    players = division.team_set.order_by('id')
    n = players.count()
    # Every round needs groups of 4 (two partner pairs), so the count must divide by 4.
    if n < 4 or n % 4 != 0:
        messages.error(request, 'Scramble needs 4, 8, 12... players.')
        return redirect('tournaments:division', division_id=division.id)

    # Start fresh, then save one ScrambleGame for each game.
    division.scramblegame_set.all().delete()
    schedule = build_scramble(players)
    for round_number, game_number, a1, a2, b1, b2 in schedule:
        ScrambleGame.objects.create(division=division, round_number=round_number,
                                    game_number=game_number, a1=a1, a2=a2, b1=b1, b2=b2)
    messages.success(request, f'Scramble created: {len(schedule)} games in {n - 1} rounds.')
    return redirect('tournaments:division', division_id=division.id)


@login_required
def edit_game(request, game_id):
    game = get_object_or_404(Game, id=game_id)
    tournament = game.division.tournament
    if not is_admin(request.user, tournament):
        raise Http404

    if request.method != 'POST':
        # GET: show the form filled in with the current court and time
        form = GameScheduleForm(instance=game)
    else:
        # POST: save the new court and time over the same game
        form = GameScheduleForm(instance=game, data=request.POST)
        if form.is_valid():
            # Court number, court clash, and player clash checks (across every division).
            problem = schedule_problem(game, form.cleaned_data['court'],
                                       form.cleaned_data['start_time'])
            if problem:
                form.add_error(None, problem)
            if not form.errors:
                form.save()
                return redirect('tournaments:division', division_id=game.division.id)

    context = {'game': game, 'form': form}
    return render(request, 'tournaments/edit_game.html', context)


@login_required
def auto_courts(request, division_id):
    division = get_object_or_404(Division, id=division_id)
    tournament = division.tournament
    if not is_admin(request.user, tournament):
        raise Http404
    if request.method == 'POST':
        no_time = 0
        no_court = 0
        for week, games in games_by_night(division).items():
            # Courts other divisions use that night count as taken.
            bookings = night_bookings(tournament, week, skip_division=division)
            timed = [game for game in games if game.start_time is not None]
            no_time += len(games) - len(timed)
            no_court += assign_courts(timed, bookings, tournament.num_courts)
            for game in timed:
                game.save()
        messages.success(request, 'Courts assigned.')
        if no_time:
            messages.warning(request, f'Games without a time were skipped ({no_time}). '
                                      'Set their times first.')
        if no_court:
            messages.warning(request, f'Some games had no free court at their time ({no_court}). '
                                      'They are under "Needs a court and time".')
    return redirect('tournaments:division', division_id=division.id)


@login_required
def copy_week_one(request, division_id):
    division = get_object_or_404(Division, id=division_id)
    tournament = division.tournament
    if not is_admin(request.user, tournament):
        raise Http404
    if division.format == 'scramble':
        messages.error(request, 'Not used for scramble.')
        return redirect('tournaments:division', division_id=division.id)
    if request.method == 'POST':
        # Week 1's (time, court) slots, earliest first.
        week_one = division.game_set.filter(week=1).exclude(start_time=None).exclude(court=None)
        slots = sorted((game.start_time, game.court) for game in week_one)
        if not slots:
            messages.error(request, "Set week 1's times and courts first.")
            return redirect('tournaments:division', division_id=division.id)
        leftovers = 0
        for week, games in games_by_night(division).items():
            if week == 1:
                continue
            bookings = night_bookings(tournament, week, skip_division=division)
            # Arrange this week's games into week 1's slots so nobody plays twice at once.
            leftovers += len(place_in_slots(games, bookings, slots, division.game_length()))
            for game in games:
                game.save()
        if leftovers:
            messages.warning(request, f"Copied week 1's times and courts. Some games ({leftovers}) "
                                      "didn't fit without double-booking a team. They are under "
                                      '"Needs a court and time" in their week.')
        else:
            messages.success(request, "Copied week 1's times and courts to every week.")
    return redirect('tournaments:division', division_id=division.id)


@login_required
def auto_times(request, division_id):
    division = get_object_or_404(Division, id=division_id)
    tournament = division.tournament
    if not is_admin(request.user, tournament):
        raise Http404

    if request.method != 'POST':
        # GET: show an empty form
        form = AutoTimesForm()
    else:
        # POST: fill in a court and time for every game
        form = AutoTimesForm(data=request.POST)
        if form.is_valid():
            first_time = form.cleaned_data['first_time']
            leftovers = 0
            for week, games in games_by_night(division).items():
                # Courts and players other divisions use that night count as taken.
                bookings = night_bookings(tournament, week, skip_division=division)
                leftovers += len(place_in_waves(games, bookings, first_time,
                                                division.game_length(), tournament.num_courts))
                for game in games:
                    game.save()
            if leftovers:
                messages.warning(request, f"Times and courts filled in, but some games ({leftovers}) "
                                          "didn't fit before midnight. Try an earlier start time.")
            else:
                messages.success(request, 'Times and courts filled in.')
            return redirect('tournaments:division', division_id=division.id)

    context = {'division': division, 'form': form}
    return render(request, 'tournaments/auto_times.html', context)


@login_required
def enter_score(request, game_id):
    game = get_object_or_404(Game, id=game_id)
    if not can_enter_score(request.user, game):
        raise Http404

    if request.method != 'POST':
        # GET: show the form (filled in if a score already exists)
        form = ScoreForm(instance=game)
    else:
        # POST: save the score over the same game
        form = ScoreForm(instance=game, data=request.POST)
    # Label each box with the team's name instead of "Team1 score".
    form.fields['team1_score'].label = game.team1.name
    form.fields['team2_score'].label = game.team2.name

    if request.method == 'POST' and form.is_valid():
        score1 = form.cleaned_data['team1_score']
        score2 = form.cleaned_data['team2_score']
        if score1 == score2:
            form.add_error(None, "Scores can't be tied.")
        # Players must enter a score that fits the division's rules. Admins can enter anything.
        elif not is_admin(request.user, game.division.tournament):
            problem = score_problem(game.division, score1, score2)
            if problem:
                form.add_error(None, problem)
        if not form.errors:
            game = form.save(commit=False)
            # A real score replaces a forfeit (only admins can change a forfeit's score).
            game.forfeit = False
            # Remember who entered it, in case the score is ever questioned.
            game.score_entered_by = request.user
            game.save()
            return redirect('tournaments:division', division_id=game.division.id)

    context = {'game': game, 'form': form}
    return render(request, 'tournaments/enter_score.html', context)


@login_required
def drop_team(request, team_id):
    team = get_object_or_404(Team, id=team_id)
    division = team.division
    if not is_admin(request.user, division.tournament):
        raise Http404
    if division.format == 'scramble':
        messages.error(request, "Dropouts aren't supported in scramble.")
        return redirect('tournaments:division', division_id=division.id)
    if team.dropped:
        messages.error(request, f'{team.name} has already dropped out.')
        return redirect('tournaments:division', division_id=division.id)

    # With no schedule yet there's nothing to forfeit, so the team is removed and its spot opens up.
    no_schedule = not division.game_set.exists()

    if request.method == 'POST':
        if no_schedule:
            name = team.name
            team.delete()
            messages.success(request, f'{name} removed.')
            return redirect('tournaments:division', division_id=division.id)
        team.dropped = True
        team.save()
        count = forfeit_remaining_games(team)
        # Use "game" and "forfeit" (not plural) when exactly one game changed.
        if count == 1:
            messages.success(request, f'{team.name} dropped. 1 game marked as a forfeit.')
        else:
            messages.success(request, f'{team.name} dropped. {count} games marked as forfeits.')
        return redirect('tournaments:division', division_id=division.id)

    # GET: ask the admin to confirm first, since this can't be undone here.
    context = {'team': team, 'no_schedule': no_schedule}
    return render(request, 'tournaments/drop_team.html', context)


@login_required
def edit_scramble_game(request, game_id):
    game = get_object_or_404(ScrambleGame, id=game_id)
    tournament = game.division.tournament
    if not is_admin(request.user, tournament):
        raise Http404

    if request.method != 'POST':
        # GET: show the form filled in with the current court and time
        form = ScrambleScheduleForm(instance=game)
    else:
        # POST: save the new court and time over the same game
        form = ScrambleScheduleForm(instance=game, data=request.POST)
        if form.is_valid():
            # Court number, court clash, and player clash checks (across every division).
            problem = schedule_problem(game, form.cleaned_data['court'],
                                       form.cleaned_data['start_time'])
            if problem:
                form.add_error(None, problem)
            if not form.errors:
                form.save()
                return redirect('tournaments:division', division_id=game.division.id)

    context = {'game': game, 'form': form}
    return render(request, 'tournaments/edit_scramble_game.html', context)


@login_required
def enter_scramble_score(request, game_id):
    game = get_object_or_404(ScrambleGame, id=game_id)
    if not can_enter_scramble_score(request.user, game):
        raise Http404

    if request.method != 'POST':
        # GET: show the form (filled in if a score already exists)
        form = ScrambleScoreForm(instance=game)
    else:
        # POST: save the score over the same game
        form = ScrambleScoreForm(instance=game, data=request.POST)
    # Label each box with the two partners' names.
    form.fields['a_score'].label = f'{game.a1.name} and {game.a2.name}'
    form.fields['b_score'].label = f'{game.b1.name} and {game.b2.name}'

    if request.method == 'POST' and form.is_valid():
        score_a = form.cleaned_data['a_score']
        score_b = form.cleaned_data['b_score']
        if score_a == score_b:
            form.add_error(None, "Scores can't be tied.")
        # Players must enter a score that fits the division's rules. Admins can enter anything.
        elif not is_admin(request.user, game.division.tournament):
            problem = score_problem(game.division, score_a, score_b)
            if problem:
                form.add_error(None, problem)
        if not form.errors:
            game = form.save(commit=False)
            # Remember who entered it, in case the score is ever questioned.
            game.score_entered_by = request.user
            game.save()
            return redirect('tournaments:division', division_id=game.division.id)

    context = {'game': game, 'form': form}
    return render(request, 'tournaments/enter_scramble_score.html', context)


@login_required
def leave_team(request, team_id):
    team = get_object_or_404(Team, id=team_id)
    division = team.division
    # Only someone on the team can leave it.
    if request.user != team.captain and request.user != team.partner:
        raise Http404
    if request.method == 'POST':
        if registration_closed(division):
            messages.error(request, 'The schedule is built, so ask an admin to make changes.')
        elif request.user == team.partner:
            team.partner = None
            team.save()
            messages.success(request, f'You left {team.name}.')
        elif team.partner:
            # The captain leaves, so the partner takes over the team and its spot.
            team.captain = team.partner
            team.partner = None
            team.save()
            messages.success(request, f'You left {team.name}. Your partner is now the captain.')
        else:
            # A captain on their own (or a scramble player): the team goes and the spot opens up.
            name = team.name
            team.delete()
            messages.success(request, f'You left. {name} was removed.')
    return redirect('tournaments:division', division_id=division.id)


@login_required
def remove_partner(request, team_id):
    team = get_object_or_404(Team, id=team_id)
    # Only the captain can remove a partner.
    if request.user != team.captain:
        raise Http404
    if request.method == 'POST':
        if registration_closed(team.division):
            messages.error(request, 'The schedule is built, so ask an admin to make changes.')
        elif team.partner is None:
            messages.error(request, "There's no partner to remove.")
        else:
            team.partner = None
            team.save()
            messages.success(request, 'Partner removed.')
    return redirect('tournaments:division', division_id=team.division.id)


@login_required
def leave_tournament(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    if request.method == 'POST':
        if not is_member(request.user, tournament):
            messages.info(request, "You're not in this tournament.")
        elif is_admin(request.user, tournament):
            messages.error(request, "Admins can't leave their own tournament.")
        elif on_team_in_tournament(request.user, tournament):
            messages.error(request, 'Leave your team first.')
        else:
            tournament.members.remove(request.user)
            messages.success(request, f'You left {tournament.name}.')
    return redirect('tournaments:tournament', tournament_id=tournament.id)


@login_required
def delete_tournament(request, tournament_id):
    tournament = get_object_or_404(Tournament, id=tournament_id)
    if not can_delete_tournament(request.user, tournament):
        raise Http404
    if request.method == 'POST':
        name = tournament.name
        # Deletes its divisions, teams, games, and invites too (on_delete=CASCADE).
        tournament.delete()
        messages.success(request, f'Deleted {name}.')
        return redirect('tournaments:index')

    # GET: show what will be lost and ask first.
    context = {
        'tournament': tournament,
        'division_count': tournament.division_set.count(),
        'team_count': Team.objects.filter(division__tournament=tournament).count(),
        'game_count': (Game.objects.filter(division__tournament=tournament).count() +
                       ScrambleGame.objects.filter(division__tournament=tournament).count()),
        'has_scores': tournament_has_scores(tournament),
    }
    return render(request, 'tournaments/delete_tournament.html', context)
