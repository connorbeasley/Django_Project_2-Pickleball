from django.test import TestCase
from django.contrib.auth.models import User


class LogoutTests(TestCase):
    def setUp(self):
        # A fresh test database is made for each test, so this user only exists here.
        self.user = User.objects.create_user(username='player1', password='testpass123')
        self.client.login(username='player1', password='testpass123')

    def test_get_does_not_log_out(self):
        self.client.get('/users/logout/')
        # _auth_user_id is how Django remembers who is logged in.
        self.assertIn('_auth_user_id', self.client.session)

    def test_post_logs_out(self):
        response = self.client.post('/users/logout/')
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertContains(response, 'You have been logged out')


class RemovedPagesTests(TestCase):
    def test_password_pages_are_gone(self):
        self.assertEqual(self.client.get('/users/password_reset/').status_code, 404)
        self.assertEqual(self.client.get('/users/password_change/').status_code, 404)


# Spec 20: registration asks for a first and last name.
class RegisterTests(TestCase):
    def data(self, **changes):
        data = {'username': 'pat', 'first_name': 'Pat', 'last_name': 'Smith',
                'password1': 'pickle-ball-42', 'password2': 'pickle-ball-42'}
        data.update(changes)
        return data

    def test_register_with_names(self):
        self.client.post('/users/register/', self.data())
        user = User.objects.get(username='pat')
        self.assertEqual((user.first_name, user.last_name), ('Pat', 'Smith'))
        # Registering logs the new user in.
        self.assertEqual(int(self.client.session['_auth_user_id']), user.id)

    def test_names_are_required(self):
        response = self.client.post('/users/register/', self.data(last_name=''))
        self.assertIn('last_name', response.context['form'].errors)
        self.assertFalse(User.objects.filter(username='pat').exists())
