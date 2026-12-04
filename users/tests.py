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
