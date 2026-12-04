from django.test import TestCase

from .forms import TournamentForm, DivisionForm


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
