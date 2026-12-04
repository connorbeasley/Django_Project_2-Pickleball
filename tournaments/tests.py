from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse

from .forms import TournamentForm, DivisionForm
from .models import Tournament, Division, Team
from .helpers import is_member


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
            'max_meetings_per_night': 1}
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
