import datetime

from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.models import User
from django.urls import reverse

from .forms import TournamentForm, DivisionForm
from .models import Tournament, Division, Team, Game, ScrambleGame, Invite
from .helpers import (is_member, make_join_code, build_schedule, build_scramble, week_of, booking,
                      slot_is_free, court_board, schedule_rounds, rank_rows, standings,
                      can_enter_score, can_invite, games_per_team)


class NotFoundPageTests(TestCase):
    def test_unknown_url_shows_our_404_page(self):
        # Tests run with DEBUG off, like the live site.
        response = self.client.get('/does-not-exist/')
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, 'Page not found', status_code=404)


# Spec 14: forms refuse numbers that make no sense.
def tournament_data(**changes):
    # A valid tournament form, with any fields swapped out by the test.
    data = {'name': 'Test League', 'start_date': '2026-12-01', 'num_weeks': 4, 'num_courts': 4,
            'ranking_method': 'wins', 'game_minutes': 30, 'points_to_win': 11, 'win_by_two': True}
    data.update(changes)
    return data


def division_data(**changes):
    # A valid division form, with any fields swapped out by the test.
    data = {'level': 'beginner', 'format': 'womens', 'max_teams': 4, 'games_per_week': 3,
            'max_meetings_per_night': 1, 'scramble_week': 1}
    data.update(changes)
    return data


class TournamentFormTests(TestCase):
    def test_valid_tournament(self):
        self.assertTrue(TournamentForm(data=tournament_data()).is_valid())

    def test_zero_is_refused(self):
        for field in ['num_weeks', 'num_courts', 'game_minutes', 'points_to_win']:
            form = TournamentForm(data=tournament_data(**{field: 0}))
            self.assertFalse(form.is_valid(), field)
            self.assertIn(field, form.errors)


class DivisionFormTests(TestCase):
    def test_valid_division(self):
        self.assertTrue(DivisionForm(data=division_data()).is_valid())

    def test_one_team_is_refused(self):
        form = DivisionForm(data=division_data(max_teams=1))
        self.assertIn('max_teams', form.errors)

    def test_zero_games_is_refused(self):
        form = DivisionForm(data=division_data(games_per_week=0))
        self.assertIn('games_per_week', form.errors)

    def test_scramble_needs_multiple_of_4(self):
        form = DivisionForm(data=division_data(format='scramble', max_teams=10))
        self.assertIn('max_teams', form.errors)
        self.assertTrue(DivisionForm(data=division_data(format='scramble', max_teams=8)).is_valid())


# Spec 15: anyone logged in can join a tournament without a code.
class OpenJoiningTests(TestCase):
    def setUp(self):
        self.director = User.objects.create_user(username='director', password='testpass123',
                                                 is_staff=True)
        self.player = User.objects.create_user(username='player', password='testpass123')
        self.tournament = Tournament.objects.create(name='Test League', start_date='2026-12-01',
                                                    num_weeks=1, join_code='ABC123')
        self.tournament.admins.add(self.director)
        self.tournament.members.add(self.director)
        self.division = Division.objects.create(tournament=self.tournament, level='beginner',
                                                format='womens', max_teams=4, games_per_week=3)
        self.join_url = reverse('tournaments:join', args=[self.tournament.id])
        self.tournament_url = reverse('tournaments:tournament', args=[self.tournament.id])
        self.division_url = reverse('tournaments:division', args=[self.division.id])

    def fill_division(self):
        # Admin-added teams have no accounts, like the real app.
        for name in ['A', 'B', 'C', 'D']:
            Team.objects.create(division=self.division, name=name)

    def test_join_with_post(self):
        self.client.login(username='player', password='testpass123')
        response = self.client.post(self.join_url, follow=True)
        self.assertTrue(is_member(self.player, self.tournament))
        self.assertContains(response, 'You joined Test League.')

    def test_get_does_not_join(self):
        self.client.login(username='player', password='testpass123')
        self.client.get(self.join_url)
        self.assertFalse(is_member(self.player, self.tournament))

    def test_logged_out_goes_to_login(self):
        response = self.client.post(self.join_url)
        self.assertIn('/users/login/', response.url)
        self.assertFalse(is_member(self.player, self.tournament))

    def test_joining_twice(self):
        self.client.login(username='player', password='testpass123')
        self.client.post(self.join_url)
        response = self.client.post(self.join_url, follow=True)
        self.assertEqual(self.tournament.members.filter(id=self.player.id).count(), 1)
        # Read the message itself (the page escapes the apostrophe as &#x27;).
        messages = [str(m) for m in response.context['messages']]
        self.assertIn("You're already in this tournament.", messages)

    def test_full_tournament_refuses(self):
        self.fill_division()
        self.client.login(username='player', password='testpass123')
        response = self.client.post(self.join_url, follow=True)
        self.assertFalse(is_member(self.player, self.tournament))
        self.assertContains(response, 'Registration is closed')
        self.assertNotContains(response, 'Join this tournament</button>')

    def test_no_divisions_can_join(self):
        self.division.delete()
        self.client.login(username='player', password='testpass123')
        self.client.post(self.join_url)
        self.assertTrue(is_member(self.player, self.tournament))

    def test_tournament_page_button(self):
        # Logged out: a login link, no button.
        response = self.client.get(self.tournament_url)
        self.assertContains(response, 'Log in to join this tournament.')
        self.assertNotContains(response, 'Join this tournament</button>')
        # Non-member: the button.
        self.client.login(username='player', password='testpass123')
        self.assertContains(self.client.get(self.tournament_url), 'Join this tournament</button>')
        # Member: no button.
        self.tournament.members.add(self.player)
        response = self.client.get(self.tournament_url)
        self.assertNotContains(response, 'Join this tournament</button>')
        self.assertContains(response, "You're in this tournament.")

    def test_division_page_prompts(self):
        self.assertContains(self.client.get(self.division_url), 'Log in to sign up.')
        self.client.login(username='player', password='testpass123')
        self.assertContains(self.client.get(self.division_url), 'Join this tournament to sign up.')
        self.tournament.members.add(self.player)
        response = self.client.get(self.division_url)
        self.assertContains(response, 'Create a team')
        self.assertNotContains(response, 'Join this tournament to sign up.')


# Spec 16: nobody is in two games at once, and no court is used twice at once.
def make_tournament(num_weeks=1, num_courts=4):
    return Tournament.objects.create(name='Test Night', start_date='2026-12-05', num_weeks=num_weeks,
                                     num_courts=num_courts, join_code=make_join_code())


def make_division(tournament, num_teams, games_per_week, meetings=1, level='beginner'):
    # A doubles division with admin-added teams and a built schedule (no times yet).
    division = Division.objects.create(tournament=tournament, level=level, format='mixed',
                                       max_teams=num_teams, games_per_week=games_per_week,
                                       max_meetings_per_night=meetings)
    teams = [Team.objects.create(division=division, name=f'{level} {i}') for i in range(num_teams)]
    for week, number, team1, team2 in build_schedule(teams, tournament.num_weeks, games_per_week):
        Game.objects.create(division=division, week=week, game_number=number, team1=team1, team2=team2)
    return division


def make_scramble(tournament, num_players):
    division = Division.objects.create(tournament=tournament, level='advanced', format='scramble',
                                       max_teams=num_players, games_per_week=1)
    players = [Team.objects.create(division=division, name=f'P{i}') for i in range(num_players)]
    for round_number, number, a1, a2, b1, b2 in build_scramble(players):
        ScrambleGame.objects.create(division=division, round_number=round_number, game_number=number,
                                    a1=a1, a2=a2, b1=b1, b2=b2)
    return division


def all_games(tournament):
    # Every game in the tournament, doubles and scramble, fresh from the database.
    games = list(Game.objects.filter(division__tournament=tournament))
    return games + list(ScrambleGame.objects.filter(division__tournament=tournament))


def assert_no_double_booking(test, games):
    # Every pair of games on the same night that overlap must use different courts and people.
    for i, a in enumerate(games):
        test.assertIsNotNone(a.start_time, f'{a} has no time')
        test.assertIsNotNone(a.court, f'{a} has no court')
        test.assertTrue(1 <= a.court <= a.division.tournament.num_courts)
        for b in games[i + 1:]:
            if week_of(a) != week_of(b):
                continue
            booking_a = booking(a)
            booking_b = booking(b)
            if booking_a['start'] < booking_b['end'] and booking_b['start'] < booking_a['end']:
                test.assertNotEqual(a.court, b.court, f'{a} and {b} share a court')
                test.assertFalse(booking_a['people'] & booking_b['people'], f'{a} and {b} share a player')


class SlotIsFreeTests(TestCase):
    def setUp(self):
        # One game already booked: 6:00 to 6:30 (360 to 390 minutes) on court 1.
        self.bookings = [{'game': None, 'start': 360, 'end': 390, 'court': 1,
                          'people': {('team', 1), ('team', 2), ('user', 7)}}]

    def test_same_court_overlapping(self):
        self.assertFalse(slot_is_free(self.bookings, 1, 375, 405, {('team', 3)}))

    def test_same_team_overlapping(self):
        self.assertFalse(slot_is_free(self.bookings, 2, 360, 390, {('team', 1)}))

    def test_same_account_on_another_team(self):
        self.assertFalse(slot_is_free(self.bookings, 2, 360, 390, {('team', 9), ('user', 7)}))

    def test_back_to_back_is_fine(self):
        self.assertTrue(slot_is_free(self.bookings, 1, 390, 420, {('team', 1)}))

    def test_other_court_other_teams(self):
        self.assertTrue(slot_is_free(self.bookings, 2, 360, 390, {('team', 3), ('team', 4)}))


class SchedulingTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser(username='boss', password='testpass123')
        self.client.force_login(self.boss)

    def auto_fill(self, division, first_time='09:00'):
        # A one-day event starting in the morning, so even big nights end before midnight.
        return self.client.post(reverse('tournaments:auto_times', args=[division.id]),
                                {'first_time': first_time}, follow=True)

    def test_auto_fill_every_size(self):
        for num_teams in range(2, 9):
            for meetings in [1, 2]:
                for weeks in [1, 4]:
                    with self.subTest(teams=num_teams, meetings=meetings, weeks=weeks):
                        tournament = make_tournament(num_weeks=weeks)
                        most = num_teams * (num_teams - 1) // 2 * meetings
                        make_division(tournament, num_teams, most, meetings)
                        self.auto_fill(tournament.division_set.first())
                        assert_no_double_booking(self, all_games(tournament))

    def test_copy_week_one_demo_layout(self):
        tournament = make_tournament(num_weeks=4)
        division = make_division(tournament, 4, 3)
        # Week 1 like the demo: games 1 and 2 at 6:00 on courts 1 and 2, game 3 at 6:30 on court 3.
        layout = {1: ('18:00', 1), 2: ('18:00', 2), 3: ('18:30', 3)}
        for game in division.game_set.filter(week=1):
            game.start_time, game.court = layout[game.game_number]
            game.save()
        self.client.post(reverse('tournaments:copy_week_one', args=[division.id]))
        games = all_games(tournament)
        assert_no_double_booking(self, games)
        slots = {(game.start_time.strftime('%H:%M'), game.court) for game in games}
        self.assertEqual(slots, {('18:00', 1), ('18:00', 2), ('18:30', 3)})

    def test_two_divisions_share_the_courts(self):
        tournament = make_tournament()
        first = make_division(tournament, 4, 2, level='beginner')
        second = make_division(tournament, 4, 6, level='advanced')
        self.auto_fill(first)
        self.auto_fill(second)
        assert_no_double_booking(self, all_games(tournament))
        # The first division uses courts 1 and 2 at 9:00, so the second fills courts 3 and 4.
        courts_at_nine = sorted(game.court for game in second.game_set.all()
                                if game.start_time.strftime('%H:%M') == '09:00')
        self.assertEqual(courts_at_nine, [3, 4])

    def test_person_in_two_divisions(self):
        tournament = make_tournament()
        first = make_division(tournament, 4, 6, level='beginner')
        second = make_division(tournament, 4, 6, level='advanced')
        player = User.objects.create_user(username='both', password='testpass123')
        for division in [first, second]:
            team = division.team_set.order_by('id').first()
            team.captain = player
            team.save()
        self.auto_fill(first)
        self.auto_fill(second)
        assert_no_double_booking(self, all_games(tournament))

    def test_scramble_8_players(self):
        tournament = make_tournament()
        division = make_scramble(tournament, 8)
        self.auto_fill(division)
        games = all_games(tournament)
        assert_no_double_booking(self, games)
        self.assertEqual({game.court for game in games}, {1, 2})
        self.assertEqual(len({game.start_time for game in games}), 7)

    def test_auto_fill_page_shows_once(self):
        tournament = make_tournament()
        division = make_division(tournament, 4, 2)
        response = self.client.get(reverse('tournaments:auto_times', args=[division.id]))
        # The explanation appears once (a broken template once repeated it all over the page).
        self.assertEqual(response.content.decode().count('Fill in a court and time'), 1)

    def test_auto_fill_stops_at_midnight(self):
        tournament = make_tournament()
        division = make_division(tournament, 8, 56, meetings=2)
        response = self.auto_fill(division, first_time='22:00')
        placed = [game for game in all_games(tournament) if game.start_time is not None]
        # Only 2 hours before midnight: some games fit, the rest wait for a time.
        self.assertTrue(0 < len(placed) < 56)
        assert_no_double_booking(self, placed)
        for game in placed:
            self.assertGreaterEqual(game.start_time, datetime.time(22, 0))
        messages = [str(m) for m in response.context['messages']]
        self.assertIn("didn't fit before midnight", messages[0])

    def test_scramble_20_players(self):
        tournament = make_tournament()
        make_scramble(tournament, 20)
        self.auto_fill(tournament.division_set.first())
        assert_no_double_booking(self, all_games(tournament))

    def test_edit_game_refuses_team_clash(self):
        tournament = make_tournament()
        division = make_division(tournament, 4, 3)
        # Games 1 and 3 share a team (the round robin pairs team 0 in both).
        game1 = division.game_set.get(game_number=1)
        game3 = division.game_set.get(game_number=3)
        game1.start_time, game1.court = '18:00', 1
        game1.save()
        response = self.client.post(reverse('tournaments:edit_game', args=[game3.id]),
                                    {'court': 2, 'start_time': '18:00'})
        self.assertContains(response, 'Someone in this game is already playing at 6:00 PM')
        game3.refresh_from_db()
        self.assertIsNone(game3.start_time)

    def test_edit_game_sees_scramble_courts(self):
        tournament = make_tournament()
        division = make_division(tournament, 4, 2)
        scramble = make_scramble(tournament, 8)
        scramble_game = scramble.scramblegame_set.first()
        scramble_game.start_time, scramble_game.court = '18:00', 1
        scramble_game.save()
        game = division.game_set.first()
        response = self.client.post(reverse('tournaments:edit_game', args=[game.id]),
                                    {'court': 1, 'start_time': '18:15'})
        self.assertContains(response, 'Court 1 is already used by Advanced Scramble')

    def test_auto_courts_keeps_times(self):
        tournament = make_tournament()
        division = make_division(tournament, 4, 3)
        # Games 1 and 2 don't share a team, so both can play at 6:00. Game 3 is at 6:30.
        for game in division.game_set.all():
            game.start_time = '18:30' if game.game_number == 3 else '18:00'
            game.save()
        self.client.post(reverse('tournaments:auto_courts', args=[division.id]))
        courts = {game.game_number: game.court for game in division.game_set.all()}
        self.assertEqual(courts, {1: 1, 2: 2, 3: 1})

    def test_board_shows_only_used_courts(self):
        tournament = make_tournament()
        division = make_division(tournament, 4, 2)
        game1, game2 = division.game_set.order_by('game_number')
        game1.start_time, game1.court = datetime.time(18, 0), 1
        game2.start_time, game2.court = datetime.time(18, 0), 3
        board = court_board([game1, game2], 4)
        self.assertEqual(board['courts'], [1, 3])
        self.assertEqual(board['rows'][0]['cells'], [game1, game2])


# Spec 17: the bracket-style rounds view, seeds, and page titles.
class RoundsViewTests(TestCase):
    def setUp(self):
        self.tournament = make_tournament()
        self.division = make_division(self.tournament, 4, 3)
        self.games = list(self.division.game_set.order_by('game_number'))
        self.url = reverse('tournaments:division', args=[self.division.id])

    def test_doubles_rounds_by_time(self):
        game1, game2, game3 = self.games
        game1.start_time, game1.court = datetime.time(18, 30), 1
        game2.start_time, game2.court = datetime.time(18, 0), 2
        # game3 has no time yet, so it goes last.
        rounds = schedule_rounds([game1, game2, game3])
        self.assertEqual([r['title'] for r in rounds], ['Round 1', 'Round 2', 'No time yet'])
        self.assertEqual(rounds[0]['games'], [game2])
        self.assertEqual(rounds[0]['time'], datetime.time(18, 0))
        self.assertEqual(rounds[2]['games'], [game3])

    def test_scramble_rounds_by_round_number(self):
        scramble = make_scramble(self.tournament, 8)
        rounds = schedule_rounds(list(scramble.scramblegame_set.all()))
        self.assertEqual(len(rounds), 7)
        self.assertTrue(all(len(r['games']) == 2 for r in rounds))

    def test_rounds_tab_and_board_tab(self):
        for game in self.games:
            game.start_time, game.court = datetime.time(18, 0), game.game_number
            game.save()
        rounds_page = self.client.get(self.url + '?view=rounds')
        self.assertContains(rounds_page, 'Round 1')
        self.assertContains(rounds_page, self.games[0].team1.name)
        board_page = self.client.get(self.url)
        self.assertContains(board_page, 'Court 1')
        self.assertNotContains(board_page, 'class="round-col"')

    def test_winner_gets_seed_1(self):
        game = self.games[0]
        game.team1_score, game.team2_score = 4, 11
        game.save()
        response = self.client.get(self.url + '?view=rounds')
        first = [g for g in response.context['boards'][0]['rounds'][0]['games'] if g.id == game.id]
        # team2 won the only scored game, so it leads the standings.
        self.assertEqual(response.context['standings_rows'][0]['team'], game.team2)
        self.assertEqual(first[0].seed2, 1)

    def test_page_titles(self):
        response = self.client.get(reverse('tournaments:tournament', args=[self.tournament.id]))
        self.assertContains(response, '<title>Test Night · Waco Regional Pickleball</title>')


# Spec 18: standings order (win %, then points, then +/-), forfeits, dropped teams.
def standings_row(name, wins, losses, points, allowed, dropped=False):
    # A fake standings row around an unsaved team, so rank_rows can be tested on its own.
    return {'team': Team(name=name, dropped=dropped), 'played': wins + losses, 'wins': wins,
            'losses': losses, 'points': points, 'allowed': allowed}


def ranked_names(rows, ranking_method='wins'):
    return [row['team'].name for row in rank_rows(rows, ranking_method)]


class RankRowsTests(TestCase):
    def test_win_pct_beats_more_wins(self):
        # 2-1 (.667) ranks above 2-2 (.500), even with fewer points.
        rows = [standings_row('Ben', 2, 2, 41, 40), standings_row('Erin', 2, 1, 29, 21)]
        self.assertEqual(ranked_names(rows), ['Erin', 'Ben'])

    def test_winless_teams_go_by_points(self):
        # 0-3 and 0-4 are both .000, so points scored decides.
        rows = [standings_row('Dev', 0, 4, 28, 44), standings_row('Amy', 0, 3, 27, 34)]
        self.assertEqual(ranked_names(rows), ['Dev', 'Amy'])

    def test_same_record_more_points_first(self):
        rows = [standings_row('A', 3, 1, 38, 20), standings_row('B', 3, 1, 40, 39)]
        self.assertEqual(ranked_names(rows), ['B', 'A'])

    def test_same_record_and_points_better_diff_first(self):
        rows = [standings_row('A', 3, 1, 39, 31), standings_row('B', 3, 1, 39, 28)]
        self.assertEqual(ranked_names(rows), ['B', 'A'])

    def test_all_equal_goes_by_name(self):
        rows = [standings_row('Zed', 1, 1, 20, 20), standings_row('Amy', 1, 1, 20, 20)]
        self.assertEqual(ranked_names(rows), ['Amy', 'Zed'])

    def test_points_mode(self):
        # More points first, even with fewer wins.
        rows = [standings_row('A', 3, 0, 33, 10), standings_row('B', 1, 2, 40, 35)]
        self.assertEqual(ranked_names(rows, 'points'), ['B', 'A'])

    def test_dropped_team_is_last(self):
        rows = [standings_row('Dropped', 4, 0, 44, 10, dropped=True), standings_row('Active', 0, 4, 10, 44)]
        self.assertEqual(ranked_names(rows), ['Active', 'Dropped'])
        self.assertEqual(ranked_names(rows, 'points'), ['Active', 'Dropped'])

    def test_no_games(self):
        rows = rank_rows([standings_row('B', 0, 0, 0, 0), standings_row('A', 0, 0, 0, 0)], 'wins')
        self.assertEqual([row['team'].name for row in rows], ['A', 'B'])
        self.assertEqual(rows[0]['pct_display'], '.000')

    def test_pct_display(self):
        rows = rank_rows([standings_row('A', 2, 1, 0, 0), standings_row('B', 3, 0, 0, 0)], 'wins')
        self.assertEqual({row['team'].name: row['pct_display'] for row in rows}, {'A': '.667', 'B': '1.000'})


class StandingsPageTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser(username='boss', password='testpass123')
        self.tournament = make_tournament()
        self.division = make_division(self.tournament, 4, 6)
        self.url = reverse('tournaments:division', args=[self.division.id])

    def test_forfeit_counts_as_win_but_no_points(self):
        self.client.force_login(self.boss)
        dropped = self.division.team_set.order_by('id').first()
        self.client.post(reverse('tournaments:drop_team', args=[dropped.id]))
        rows = standings(self.division)
        # Every active team won its forfeit against the dropped team, with no points from it.
        for row in rows[:3]:
            self.assertEqual(row['wins'], 1)
            self.assertEqual(row['points'], 0)
            self.assertEqual(row['diff'], 0)
        self.assertEqual(rows[3]['team'], dropped)
        self.assertEqual(rows[3]['losses'], 3)

    def test_page_shows_ranking_steps(self):
        response = self.client.get(self.url)
        self.assertContains(response, 'How teams are ranked')
        self.assertContains(response, 'W%')
        page = response.content.decode()
        # Wins mode: win % is step 1, then points, then +/-.
        self.assertLess(page.index('<li>Wins and losses (win %)</li>'), page.index('<li>Points scored</li>'))
        self.assertLess(page.index('<li>Points scored</li>'), page.index('<li>Point differential (+/-)</li>'))
        self.tournament.ranking_method = 'points'
        self.tournament.save()
        page = self.client.get(self.url).content.decode()
        self.assertLess(page.index('<li>Points scored</li>'), page.index('<li>Wins and losses (win %)</li>'))


# Spec 19: dates, status, home page order, scramble week, no early scores for players.
class DateTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()

    def league(self, start, weeks=4, name='League'):
        return Tournament.objects.create(name=name, start_date=start, num_weeks=weeks,
                                         join_code=make_join_code())

    def test_time_zone(self):
        self.assertEqual(settings.TIME_ZONE, 'America/Chicago')

    def test_week_and_end_dates(self):
        tournament = self.league(datetime.date(2026, 11, 3))
        self.assertEqual(tournament.week_date(1), datetime.date(2026, 11, 3))
        self.assertEqual(tournament.week_date(3), datetime.date(2026, 11, 17))
        self.assertEqual(tournament.end_date(), datetime.date(2026, 11, 24))

    def test_status(self):
        tournament = self.league(datetime.date(2026, 11, 3))
        self.assertEqual(tournament.status(datetime.date(2026, 11, 2)), 'Upcoming')
        self.assertEqual(tournament.status(datetime.date(2026, 11, 3)), 'In progress')
        self.assertEqual(tournament.status(datetime.date(2026, 11, 24)), 'In progress')
        self.assertEqual(tournament.status(datetime.date(2026, 11, 25)), 'Finished')

    def test_home_page_order(self):
        old = self.league(self.today - datetime.timedelta(days=60), weeks=1, name='Old')
        older = self.league(self.today - datetime.timedelta(days=90), weeks=1, name='Older')
        soon = self.league(self.today + datetime.timedelta(days=30), weeks=1, name='Soon')
        later = self.league(self.today + datetime.timedelta(days=60), weeks=1, name='Later')
        now = self.league(self.today - datetime.timedelta(days=7), weeks=4, name='Now')
        response = self.client.get(reverse('tournaments:index'))
        names = [t.name for t in response.context['tournaments']]
        self.assertEqual(names, ['Now', 'Soon', 'Later', 'Old', 'Older'])
        self.assertContains(response, 'In progress')

    def test_board_titles(self):
        tournament = self.league(datetime.date(2026, 11, 3))
        division = make_division(tournament, 4, 3)
        response = self.client.get(reverse('tournaments:division', args=[division.id]))
        self.assertContains(response, 'Week 2 · Tue, Nov 10')
        one_night = self.league(datetime.date(2026, 11, 21), weeks=1, name='Shootout')
        division = make_division(one_night, 4, 3)
        response = self.client.get(reverse('tournaments:division', args=[division.id]))
        titles = [board['title'] for board in response.context['boards']]
        self.assertEqual(titles, ['Sat, Nov 21'])

    def test_scramble_on_week_3(self):
        tournament = self.league(datetime.date(2026, 11, 3))
        scramble = make_scramble(tournament, 8)
        scramble.scramble_week = 3
        scramble.save()
        game = ScrambleGame.objects.filter(division=scramble).first()
        self.assertEqual(week_of(game), 3)
        self.assertEqual(game.date(), datetime.date(2026, 11, 17))
        response = self.client.get(reverse('tournaments:division', args=[scramble.id]))
        self.assertEqual(response.context['boards'][0]['title'], 'Week 3 · Tue, Nov 17')

    def test_scramble_week_past_the_end_is_refused(self):
        tournament = self.league(datetime.date(2026, 11, 3))
        boss = User.objects.create_superuser(username='boss', password='testpass123')
        self.client.force_login(boss)
        data = {'level': 'beginner', 'format': 'scramble', 'max_teams': 8, 'games_per_week': 1,
                'max_meetings_per_night': 1, 'scramble_week': 5}
        response = self.client.post(reverse('tournaments:new_division', args=[tournament.id]), data)
        self.assertContains(response, 'This tournament only has 4 weeks.')
        self.assertEqual(tournament.division_set.count(), 0)

    def test_players_wait_for_the_game_date(self):
        # Week 1 is today, week 2 is a week away.
        tournament = self.league(self.today)
        tournament.players_enter_scores = True
        tournament.save()
        division = make_division(tournament, 4, 3)
        player = User.objects.create_user(username='player', password='testpass123')
        boss = User.objects.create_superuser(username='boss', password='testpass123')
        for game in division.game_set.filter(game_number=1):
            game.team1.captain = player
            game.team1.save()
        today_game = division.game_set.get(week=1, game_number=1)
        later_game = division.game_set.get(week=2, game_number=1)
        later_game.team1.captain = player
        later_game.team1.save()
        later_game.refresh_from_db()
        self.assertTrue(can_enter_score(player, today_game))
        self.assertFalse(can_enter_score(player, later_game))
        self.assertTrue(can_enter_score(boss, later_game))
        self.client.force_login(player)
        response = self.client.get(reverse('tournaments:enter_score', args=[later_game.id]))
        self.assertEqual(response.status_code, 404)


# Spec 20: real names next to usernames.
class NameTests(TestCase):
    def setUp(self):
        self.tournament = make_tournament()
        self.dana = User.objects.create_user(username='dana', password='testpass123',
                                             first_name='Dana', last_name='Hill')
        self.tournament.admins.add(self.dana)
        self.pat = User.objects.create_user(username='pat', password='testpass123',
                                            first_name='Pat', last_name='Smith')
        self.noname = User.objects.create_user(username='noname', password='testpass123')

    def test_division_shows_names(self):
        division = make_division(self.tournament, 4, 2)
        first, second = division.team_set.order_by('id')[:2]
        first.captain = self.pat
        first.save()
        second.captain = self.noname
        second.save()
        response = self.client.get(reverse('tournaments:division', args=[division.id]))
        self.assertContains(response, 'Pat Smith (pat)')
        self.assertContains(response, 'noname')
        self.assertNotContains(response, '(noname)')

    def test_tournament_shows_organizer_names(self):
        response = self.client.get(reverse('tournaments:tournament', args=[self.tournament.id]))
        self.assertContains(response, 'Dana Hill (dana)')

    def test_scramble_signup_starts_with_name(self):
        scramble = Division.objects.create(tournament=self.tournament, level='beginner',
                                           format='scramble', max_teams=8, games_per_week=1)
        self.tournament.members.add(self.pat)
        self.client.force_login(self.pat)
        response = self.client.get(reverse('tournaments:new_team', args=[scramble.id]))
        self.assertEqual(response.context['form'].initial['name'], 'Pat Smith')


# Spec 21: invites and the inbox.
class InviteTests(TestCase):
    def setUp(self):
        self.tournament = make_tournament()
        self.director = User.objects.create_user(username='dana', password='testpass123',
                                                 first_name='Dana', last_name='Hill')
        self.tournament.admins.add(self.director)
        self.tournament.members.add(self.director)
        self.pat = User.objects.create_user(username='pat', password='testpass123',
                                            first_name='Pat', last_name='Smith')
        self.sam = User.objects.create_user(username='sam', password='testpass123')
        self.invite_url = reverse('tournaments:invite_player', args=[self.tournament.id])

    def invite(self, user, status='pending'):
        return Invite.objects.create(tournament=self.tournament, user=user, invited_by=self.director,
                                     status=status)

    def messages_of(self, response):
        return [str(m) for m in response.context['messages']]

    def test_admin_sends_invite(self):
        self.client.force_login(self.director)
        response = self.client.post(self.invite_url, {'user': self.pat.id}, follow=True)
        invite = Invite.objects.get(user=self.pat)
        self.assertEqual((invite.status, invite.invited_by), ('pending', self.director))
        self.assertIn('Invite sent to Pat Smith (pat).', self.messages_of(response))

    def test_list_leaves_out_members_and_waiting_invites(self):
        self.tournament.members.add(self.sam)
        outsider = User.objects.create_user(username='outsider', password='testpass123')
        declined = User.objects.create_user(username='declined', password='testpass123')
        self.invite(self.pat)
        self.invite(declined, status='declined')
        self.assertEqual(list(can_invite(self.tournament)), [declined, outsider])

    def test_reinvite_after_decline(self):
        old = self.invite(self.pat, status='declined')
        self.client.force_login(self.director)
        self.client.post(self.invite_url, {'user': self.pat.id})
        self.assertEqual(Invite.objects.filter(user=self.pat).count(), 1)
        old.refresh_from_db()
        self.assertEqual(old.status, 'pending')

    def test_only_admins_invite(self):
        response = self.client.post(self.invite_url, {'user': self.pat.id})
        self.assertIn('/users/login/', response.url)
        self.client.force_login(self.sam)
        response = self.client.post(self.invite_url, {'user': self.pat.id})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(Invite.objects.exists())

    def test_inbox_lists_invite(self):
        self.invite(self.pat)
        self.client.force_login(self.pat)
        response = self.client.get(reverse('tournaments:inbox'))
        self.assertContains(response, 'Test Night')
        self.assertContains(response, 'Invited by')
        self.assertContains(response, 'Dana Hill (dana)')

    def test_accept(self):
        invite = self.invite(self.pat)
        self.client.force_login(self.pat)
        response = self.client.post(reverse('tournaments:accept_invite', args=[invite.id]))
        self.assertRedirects(response, reverse('tournaments:tournament', args=[self.tournament.id]))
        invite.refresh_from_db()
        self.assertEqual(invite.status, 'accepted')
        self.assertTrue(is_member(self.pat, self.tournament))

    def test_decline(self):
        invite = self.invite(self.pat)
        self.client.force_login(self.pat)
        self.client.post(reverse('tournaments:decline_invite', args=[invite.id]))
        invite.refresh_from_db()
        self.assertEqual(invite.status, 'declined')
        self.assertFalse(is_member(self.pat, self.tournament))

    def test_get_changes_nothing(self):
        invite = self.invite(self.pat)
        self.client.force_login(self.pat)
        self.client.get(reverse('tournaments:accept_invite', args=[invite.id]))
        self.client.get(reverse('tournaments:decline_invite', args=[invite.id]))
        invite.refresh_from_db()
        self.assertEqual(invite.status, 'pending')
        self.assertFalse(is_member(self.pat, self.tournament))

    def test_someone_elses_invite(self):
        invite = self.invite(self.pat)
        self.client.force_login(self.sam)
        response = self.client.post(reverse('tournaments:accept_invite', args=[invite.id]))
        self.assertEqual(response.status_code, 404)
        self.assertFalse(is_member(self.sam, self.tournament))

    def test_answering_twice(self):
        invite = self.invite(self.pat, status='declined')
        self.client.force_login(self.pat)
        response = self.client.post(reverse('tournaments:accept_invite', args=[invite.id]), follow=True)
        self.assertIn('This invite was already answered.', self.messages_of(response))
        self.assertFalse(is_member(self.pat, self.tournament))

    def test_joining_with_code_clears_invite(self):
        invite = self.invite(self.pat)
        self.client.force_login(self.pat)
        self.client.post(reverse('tournaments:join_with_code'), {'code': self.tournament.join_code})
        invite.refresh_from_db()
        self.assertEqual(invite.status, 'accepted')

    def test_empty_inbox(self):
        self.client.force_login(self.pat)
        self.assertContains(self.client.get(reverse('tournaments:inbox')), 'No invites right now.')

    def test_navbar_count(self):
        self.client.force_login(self.pat)
        home = reverse('tournaments:index')
        self.assertNotContains(self.client.get(home), '<span class="inbox-badge">')
        self.invite(self.pat)
        self.assertContains(self.client.get(home), '<span class="inbox-badge">1</span>')

    def test_tournament_page_invite_list(self):
        self.invite(self.pat)
        url = reverse('tournaments:tournament', args=[self.tournament.id])
        self.assertNotContains(self.client.get(url), 'Pat Smith (pat)')
        self.client.force_login(self.director)
        response = self.client.get(url)
        self.assertContains(response, 'Pat Smith (pat)')
        self.assertContains(response, 'Waiting')

    def test_deleting_tournament_deletes_invites(self):
        self.invite(self.pat)
        self.tournament.delete()
        self.assertFalse(Invite.objects.exists())


# Spec 22: My games, hourly reload, rebuild confirm, preview, and small fixes.
class GamesPerTeamTests(TestCase):
    def test_counts(self):
        tournament = make_tournament()
        division = make_division(tournament, 4, 2)
        teams = list(division.team_set.order_by('id'))
        self.assertEqual(games_per_team(teams, 1, 2), (1, 1))
        self.assertEqual(games_per_team(teams, 1, 3), (1, 2))


class MyGamesTests(TestCase):
    def setUp(self):
        # Week 1 is today, so players are allowed to enter scores.
        self.tournament = Tournament.objects.create(name='Tonight', start_date=timezone.localdate(),
                                                    num_weeks=1, players_enter_scores=True,
                                                    join_code=make_join_code())
        self.division = make_division(self.tournament, 4, 3)
        self.scramble = make_scramble(self.tournament, 4)
        self.player = User.objects.create_user(username='pat', password='testpass123')
        team = self.division.team_set.order_by('id').first()
        team.captain = self.player
        team.save()
        me = self.scramble.team_set.order_by('id').first()
        me.captain = self.player
        me.save()
        self.url = reverse('tournaments:my_games')

    def test_lists_doubles_and_scramble(self):
        self.client.force_login(self.player)
        response = self.client.get(self.url)
        kinds = {game.kind for game in response.context['upcoming']}
        self.assertEqual(kinds, {'doubles', 'scramble'})
        self.assertEqual(response.context['played'], [])
        self.assertContains(response, 'Enter score')

    def test_played_after_score(self):
        game = Game.objects.filter(team1__captain=self.player).first()
        game.team1_score, game.team2_score = 11, 5
        game.save()
        self.client.force_login(self.player)
        response = self.client.get(self.url)
        self.assertEqual(response.context['played'], [game])

    def test_no_teams(self):
        other = User.objects.create_user(username='other', password='testpass123')
        self.client.force_login(other)
        self.assertContains(self.client.get(self.url), "You're not on any teams yet.")

    def test_logged_out(self):
        self.assertIn('/users/login/', self.client.get(self.url).url)


class Spec22FixTests(TestCase):
    def setUp(self):
        self.boss = User.objects.create_superuser(username='boss', password='testpass123')
        self.coadmin = User.objects.create_user(username='co', password='testpass123')
        self.tournament = make_tournament()
        self.tournament.admins.add(self.coadmin)
        self.division = make_division(self.tournament, 4, 3)
        self.division_url = reverse('tournaments:division', args=[self.division.id])

    def test_hourly_reload_on_division_only(self):
        tag = '<meta http-equiv="refresh" content="3600">'
        self.assertContains(self.client.get(self.division_url), tag)
        self.assertNotContains(self.client.get(reverse('tournaments:index')), tag)

    def test_rebuild_asks_first(self):
        self.client.force_login(self.boss)
        url = reverse('tournaments:generate_schedule', args=[self.division.id])
        ids = set(self.division.game_set.values_list('id', flat=True))
        response = self.client.get(url)
        self.assertContains(response, 'Rebuild the schedule?')
        self.assertEqual(set(self.division.game_set.values_list('id', flat=True)), ids)
        self.client.post(url)
        self.assertNotEqual(set(self.division.game_set.values_list('id', flat=True)), ids)

    def test_get_with_no_games_redirects(self):
        self.division.game_set.all().delete()
        self.client.force_login(self.boss)
        response = self.client.get(reverse('tournaments:generate_schedule', args=[self.division.id]))
        self.assertRedirects(response, self.division_url)

    def test_preview_for_admins_only(self):
        self.assertNotContains(self.client.get(self.division_url), 'Building makes')
        self.client.force_login(self.boss)
        response = self.client.get(self.division_url)
        self.assertContains(response, 'Building makes 3 games a night')
        self.assertContains(response, 'Teams play 1 to 2 games a night.')
        self.assertContains(response, 'A full round robin is 6 games a night.')

    def test_editing_a_forfeit_clears_the_tag(self):
        game = self.division.game_set.first()
        game.team1_score, game.team2_score, game.forfeit = 11, 0, True
        game.save()
        self.client.force_login(self.boss)
        self.client.post(reverse('tournaments:enter_score', args=[game.id]),
                         {'team1_score': 11, 'team2_score': 7})
        game.refresh_from_db()
        self.assertFalse(game.forfeit)
        self.assertEqual(game.team2_score, 7)

    def test_duplicate_team_names(self):
        self.division.game_set.all().delete()
        self.division.max_teams = 8
        self.division.save()
        self.client.force_login(self.boss)
        url = reverse('tournaments:new_team', args=[self.division.id])
        existing = self.division.team_set.first().name
        response = self.client.post(url, {'name': existing.upper()})
        self.assertContains(response, 'A team with that name already exists in this division.')
        self.client.post(url, {'name': 'Brand New'})
        self.assertTrue(self.division.team_set.filter(name='Brand New').exists())

    def test_duplicate_scramble_names(self):
        scramble = make_scramble(self.tournament, 4)
        scramble.scramblegame_set.all().delete()
        scramble.max_teams = 8
        scramble.save()
        self.client.force_login(self.boss)
        response = self.client.post(reverse('tournaments:new_team', args=[scramble.id]), {'name': 'p0'})
        self.assertContains(response, 'A player with that name is already signed up.')

    def test_drop_before_schedule_removes_team(self):
        self.division.game_set.all().delete()
        team = self.division.team_set.first()
        self.client.force_login(self.boss)
        url = reverse('tournaments:drop_team', args=[team.id])
        self.assertContains(self.client.get(url), "There's no schedule yet")
        self.client.post(url)
        self.assertFalse(Team.objects.filter(id=team.id).exists())

    def test_drop_with_schedule_forfeits(self):
        team = self.division.team_set.first()
        self.client.force_login(self.boss)
        self.client.post(reverse('tournaments:drop_team', args=[team.id]))
        team.refresh_from_db()
        self.assertTrue(team.dropped)
        self.assertTrue(self.division.game_set.filter(forfeit=True).exists())

    def test_coadmin_raises_max_teams(self):
        url = reverse('tournaments:edit_max_teams', args=[self.division.id])
        outsider = User.objects.create_user(username='out', password='testpass123')
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.coadmin)
        self.client.post(url, {'max_teams': 6})
        self.division.refresh_from_db()
        self.assertEqual(self.division.max_teams, 6)

    def test_no_raise_after_scores(self):
        game = self.division.game_set.first()
        game.team1_score, game.team2_score = 11, 4
        game.save()
        self.client.force_login(self.coadmin)
        response = self.client.post(reverse('tournaments:edit_max_teams', args=[self.division.id]),
                                    {'max_teams': 6})
        self.assertRedirects(response, self.division_url)
        self.division.refresh_from_db()
        self.assertEqual(self.division.max_teams, 4)

    def test_full_division_sends_admin_to_raise_page(self):
        self.client.force_login(self.coadmin)
        response = self.client.get(reverse('tournaments:new_team', args=[self.division.id]))
        self.assertRedirects(response, reverse('tournaments:edit_max_teams', args=[self.division.id]))

    def test_add_admin_twice(self):
        self.client.force_login(self.boss)
        response = self.client.post(reverse('tournaments:add_admin', args=[self.tournament.id]),
                                    {'username': 'co'})
        self.assertContains(response, 'co is already an admin.')
        self.assertEqual(self.tournament.admins.filter(id=self.coadmin.id).count(), 1)


# Spec 23: leaving a team or a tournament.
class LeaveTests(TestCase):
    def setUp(self):
        self.tournament = make_tournament()
        self.director = User.objects.create_user(username='dana', password='testpass123')
        self.tournament.admins.add(self.director)
        self.tournament.members.add(self.director)
        self.cap = User.objects.create_user(username='cap', password='testpass123')
        self.mate = User.objects.create_user(username='mate', password='testpass123')
        self.tournament.members.add(self.cap, self.mate)
        self.division = Division.objects.create(tournament=self.tournament, level='beginner',
                                                format='mixed', max_teams=4, games_per_week=2)
        self.team = Team.objects.create(division=self.division, name='Our Team', captain=self.cap,
                                        partner=self.mate)
        self.leave_url = reverse('tournaments:leave_team', args=[self.team.id])
        self.division_url = reverse('tournaments:division', args=[self.division.id])

    def build_schedule_for_test(self):
        other = Team.objects.create(division=self.division, name='Other Team')
        Game.objects.create(division=self.division, week=1, game_number=1, team1=self.team, team2=other)

    def test_partner_leaves(self):
        self.client.force_login(self.mate)
        self.client.post(self.leave_url)
        self.team.refresh_from_db()
        self.assertEqual((self.team.captain, self.team.partner), (self.cap, None))

    def test_captain_leaves_partner_takes_over(self):
        self.client.force_login(self.cap)
        self.client.post(self.leave_url)
        self.team.refresh_from_db()
        self.assertEqual((self.team.captain, self.team.partner), (self.mate, None))

    def test_solo_captain_leaves(self):
        self.team.partner = None
        self.team.save()
        self.client.force_login(self.cap)
        self.client.post(self.leave_url)
        self.assertFalse(Team.objects.filter(id=self.team.id).exists())

    def test_scramble_player_leaves(self):
        scramble = Division.objects.create(tournament=self.tournament, level='beginner',
                                           format='scramble', max_teams=8, games_per_week=1)
        player = Team.objects.create(division=scramble, name='Cap', captain=self.cap)
        self.client.force_login(self.cap)
        self.client.post(reverse('tournaments:leave_team', args=[player.id]))
        self.assertFalse(Team.objects.filter(id=player.id).exists())

    def test_remove_partner(self):
        self.client.force_login(self.cap)
        url = reverse('tournaments:remove_partner', args=[self.team.id])
        self.client.post(url)
        self.team.refresh_from_db()
        self.assertIsNone(self.team.partner)
        response = self.client.post(url, follow=True)
        self.assertIn("There's no partner to remove.", [str(m) for m in response.context['messages']])

    def test_refused_after_schedule(self):
        self.build_schedule_for_test()
        self.client.force_login(self.mate)
        self.client.post(self.leave_url)
        self.team.refresh_from_db()
        self.assertEqual(self.team.partner, self.mate)

    def test_get_changes_nothing(self):
        self.client.force_login(self.mate)
        self.client.get(self.leave_url)
        self.team.refresh_from_db()
        self.assertEqual(self.team.partner, self.mate)

    def test_strangers_get_404(self):
        stranger = User.objects.create_user(username='stranger', password='testpass123')
        self.client.force_login(stranger)
        self.assertEqual(self.client.post(self.leave_url).status_code, 404)
        self.client.force_login(self.mate)
        url = reverse('tournaments:remove_partner', args=[self.team.id])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_leave_tournament(self):
        url = reverse('tournaments:leave_tournament', args=[self.tournament.id])
        loner = User.objects.create_user(username='loner', password='testpass123')
        self.tournament.members.add(loner)
        Invite.objects.create(tournament=self.tournament, user=loner, status='pending')
        self.client.force_login(loner)
        self.client.post(url)
        self.assertFalse(is_member(loner, self.tournament))
        self.assertEqual(Invite.objects.get(user=loner).status, 'pending')

    def test_leave_tournament_refused(self):
        url = reverse('tournaments:leave_tournament', args=[self.tournament.id])
        self.client.force_login(self.cap)
        response = self.client.post(url, follow=True)
        self.assertIn('Leave your team first.', [str(m) for m in response.context['messages']])
        self.assertTrue(is_member(self.cap, self.tournament))
        self.client.force_login(self.director)
        self.client.post(url)
        self.assertTrue(is_member(self.director, self.tournament))

    def test_buttons_show_to_the_right_people(self):
        self.client.force_login(self.cap)
        page = self.client.get(self.division_url)
        self.assertContains(page, 'Leave team')
        self.assertContains(page, 'Remove partner')
        self.client.force_login(self.mate)
        page = self.client.get(self.division_url)
        self.assertContains(page, 'Leave team')
        self.assertNotContains(page, 'Remove partner')
        self.build_schedule_for_test()
        self.assertNotContains(self.client.get(self.division_url), 'Leave team')


# Spec 24: deleting a tournament.
class DeleteTournamentTests(TestCase):
    def setUp(self):
        self.director = User.objects.create_user(username='dana', password='testpass123', is_staff=True)
        self.coadmin = User.objects.create_user(username='co', password='testpass123')
        self.staff_outsider = User.objects.create_user(username='staff', password='testpass123',
                                                       is_staff=True)
        self.boss = User.objects.create_superuser(username='boss', password='testpass123')
        self.tournament = make_tournament()
        self.tournament.admins.add(self.director, self.coadmin)
        self.division = make_division(self.tournament, 4, 6)
        Invite.objects.create(tournament=self.tournament, user=self.staff_outsider)
        self.url = reverse('tournaments:delete_tournament', args=[self.tournament.id])

    def test_confirm_page_counts(self):
        self.client.force_login(self.director)
        response = self.client.get(self.url)
        self.assertContains(response, 'This removes its 1 division,')
        self.assertContains(response, '4 teams, and 6 games.')
        self.assertNotContains(response, 'Standings will be lost.')
        self.assertTrue(Tournament.objects.filter(id=self.tournament.id).exists())

    def test_warning_when_scored(self):
        game = self.division.game_set.first()
        game.team1_score, game.team2_score = 11, 3
        game.save()
        self.client.force_login(self.director)
        self.assertContains(self.client.get(self.url), 'Standings will be lost.')

    def test_delete_removes_everything(self):
        self.client.force_login(self.director)
        response = self.client.post(self.url, follow=True)
        self.assertRedirects(response, reverse('tournaments:index'))
        self.assertIn('Deleted Test Night.', [str(m) for m in response.context['messages']])
        for model in [Tournament, Division, Team, Game, Invite]:
            self.assertFalse(model.objects.exists(), model.__name__)

    def test_who_can_delete(self):
        self.assertIn('/users/login/', self.client.get(self.url).url)
        for user in [self.coadmin, self.staff_outsider]:
            self.client.force_login(user)
            self.assertEqual(self.client.post(self.url).status_code, 404)
        self.client.force_login(self.coadmin)
        page = self.client.get(reverse('tournaments:tournament', args=[self.tournament.id]))
        self.assertNotContains(page, 'Delete tournament')
        self.client.force_login(self.boss)
        self.client.post(self.url)
        self.assertFalse(Tournament.objects.exists())


# Spec 25: who entered each score.
class EnteredByTests(TestCase):
    def setUp(self):
        # Week 1 is today and players enter their own scores.
        self.tournament = Tournament.objects.create(name='Tonight', start_date=timezone.localdate(),
                                                    num_weeks=1, players_enter_scores=True,
                                                    join_code=make_join_code())
        self.division = make_division(self.tournament, 4, 3)
        self.game = self.division.game_set.get(game_number=1)
        self.player = User.objects.create_user(username='pat', password='testpass123',
                                               first_name='Pat', last_name='Smith')
        self.game.team1.captain = self.player
        self.game.team1.save()
        self.boss = User.objects.create_superuser(username='boss', password='testpass123')
        self.score_url = reverse('tournaments:enter_score', args=[self.game.id])
        self.division_url = reverse('tournaments:division', args=[self.division.id])

    def test_player_then_admin(self):
        self.client.force_login(self.player)
        self.client.post(self.score_url, {'team1_score': 11, 'team2_score': 5})
        self.game.refresh_from_db()
        self.assertEqual(self.game.score_entered_by, self.player)
        page = self.client.get(self.division_url)
        self.assertContains(page, '<div class="entered-by">Entered by')
        self.assertContains(page, 'Pat Smith (pat)')
        self.client.force_login(self.boss)
        self.client.post(self.score_url, {'team1_score': 11, 'team2_score': 8})
        self.game.refresh_from_db()
        self.assertEqual(self.game.score_entered_by, self.boss)

    def test_scramble_records_player(self):
        scramble = make_scramble(self.tournament, 4)
        game = scramble.scramblegame_set.first()
        game.a1.captain = self.player
        game.a1.save()
        self.client.force_login(self.player)
        self.client.post(reverse('tournaments:enter_scramble_score', args=[game.id]),
                         {'a_score': 11, 'b_score': 6})
        game.refresh_from_db()
        self.assertEqual(game.score_entered_by, self.player)

    def test_forfeits_have_no_name(self):
        self.client.force_login(self.boss)
        self.client.post(reverse('tournaments:drop_team', args=[self.game.team2.id]))
        for game in self.division.game_set.filter(forfeit=True):
            self.assertIsNone(game.score_entered_by)

    def test_old_scores_show_nothing(self):
        self.game.team1_score, self.game.team2_score = 11, 2
        self.game.save()
        response = self.client.get(self.division_url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '<div class="entered-by">')

    def test_deleted_account_keeps_score(self):
        self.client.force_login(self.player)
        self.client.post(self.score_url, {'team1_score': 11, 'team2_score': 5})
        self.player.delete()
        self.game.refresh_from_db()
        self.assertEqual((self.game.team1_score, self.game.team2_score), (11, 5))
        self.assertIsNone(self.game.score_entered_by)
