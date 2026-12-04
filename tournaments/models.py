import datetime

from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator


class Tournament(models.Model):
    RANKING_CHOICES = [('wins', 'Wins and losses'), ('points', 'Total points')]

    name = models.CharField(max_length=100)
    # First night of play
    start_date = models.DateField()
    # 1 means a one-day event
    num_weeks = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    num_courts = models.PositiveIntegerField(default=4, validators=[MinValueValidator(1)])
    ranking_method = models.CharField(max_length=10, choices=RANKING_CHOICES, default='wins')
    players_enter_scores = models.BooleanField(default=False)
    # How long one game lasts, for every division (a division can override it)
    game_minutes = models.PositiveIntegerField(default=30, validators=[MinValueValidator(1)])
    # What games are played to, and whether the winner must lead by 2 (divisions can override)
    points_to_win = models.PositiveIntegerField(default=11, validators=[MinValueValidator(1)])
    win_by_two = models.BooleanField(default=True)
    # Set by the view, not the form
    join_code = models.CharField(max_length=8, unique=True)
    admins = models.ManyToManyField(User, related_name='admin_tournaments')
    members = models.ManyToManyField(User, related_name='joined_tournaments', blank=True)
    date_added = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    def week_date(self, week):
        # Week 1 is the start date. Every week after that is 7 days later.
        return self.start_date + datetime.timedelta(days=7 * (week - 1))

    def end_date(self):
        # The last night of play.
        return self.week_date(self.num_weeks)

    def status(self, today=None):
        # Tests can pass in a day. Otherwise it's today in Waco (TIME_ZONE in settings).
        if today is None:
            today = timezone.localdate()
        if today < self.start_date:
            return 'Upcoming'
        if today > self.end_date():
            return 'Finished'
        return 'In progress'


class Division(models.Model):
    LEVEL_CHOICES = [
        ('beginner', 'Beginner'),
        ('intermediate', 'Intermediate'),
        ('advanced', 'Advanced'),
    ]
    FORMAT_CHOICES = [
        ('mixed', 'Mixed doubles'),
        ('mens', "Men's doubles"),
        ('womens', "Women's doubles"),
        ('scramble', 'Scramble'),
    ]
    MEETING_CHOICES = [(1, 'Once'), (2, 'Twice')]
    WIN_BY_TWO_CHOICES = [('', "Use the tournament's setting"), ('yes', 'Yes'), ('no', 'No')]

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE)
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES)
    format = models.CharField(max_length=20, choices=FORMAT_CHOICES)
    # For scramble this means max players
    max_teams = models.PositiveIntegerField(validators=[MinValueValidator(2)])
    # Total games in this division each night
    games_per_week = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    max_meetings_per_night = models.PositiveIntegerField(choices=MEETING_CHOICES, default=1)
    # Blank means "use the tournament's game length"
    game_minutes = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    # Blank means "use the tournament's" for both of these
    points_to_win = models.PositiveIntegerField(null=True, blank=True,
                                                validators=[MinValueValidator(1)])
    win_by_two = models.CharField(max_length=3, blank=True, choices=WIN_BY_TWO_CHOICES)
    # Which week a scramble is played on (a scramble is one night). Only used by scramble divisions.
    scramble_week = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])

    def __str__(self):
        # For example: "Beginner Women's doubles"
        return f"{self.get_level_display()} {self.get_format_display()}"

    def clean(self):
        # Every scramble round needs groups of 4, so the max must divide by 4.
        if self.format == 'scramble' and self.max_teams and self.max_teams % 4 != 0:
            raise ValidationError({'max_teams': 'A scramble needs 4, 8, 12... players.'})

    def game_length(self):
        # This division's own length if set, otherwise the tournament's.
        if self.game_minutes:
            return self.game_minutes
        return self.tournament.game_minutes

    def target_points(self):
        # This division's own target if set, otherwise the tournament's.
        if self.points_to_win:
            return self.points_to_win
        return self.tournament.points_to_win

    def needs_win_by_two(self):
        # 'yes' / 'no' override the tournament; blank means use the tournament's setting.
        if self.win_by_two == 'yes':
            return True
        if self.win_by_two == 'no':
            return False
        return self.tournament.win_by_two


class Team(models.Model):
    division = models.ForeignKey(Division, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    captain = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name='captain_teams')
    partner = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name='partner_teams')
    dropped = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Game(models.Model):
    division = models.ForeignKey(Division, on_delete=models.CASCADE)
    week = models.PositiveIntegerField()
    # Position within the week: 1, 2, 3...
    game_number = models.PositiveIntegerField()
    team1 = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='team1_games')
    team2 = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='team2_games')
    court = models.PositiveIntegerField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    team1_score = models.PositiveIntegerField(null=True, blank=True)
    team2_score = models.PositiveIntegerField(null=True, blank=True)
    forfeit = models.BooleanField(default=False)
    # Who entered (or last changed) the score. Kept empty for forfeits and old scores.
    score_entered_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                         related_name='games_scored')

    def __str__(self):
        return f"Week {self.week}: {self.team1} vs {self.team2}"

    def clean(self):
        # Pickleball games can't end tied, so refuse it everywhere (including /admin).
        if self.team1_score is not None and self.team1_score == self.team2_score:
            raise ValidationError("Scores can't be tied.")

    def date(self):
        # The night this game is played.
        return self.division.tournament.week_date(self.week)

    def winner(self):
        # No winner until both scores are in.
        if self.team1_score is None or self.team2_score is None:
            return None
        if self.team1_score > self.team2_score:
            return self.team1
        if self.team2_score > self.team1_score:
            return self.team2
        # A tie has no winner. (Pickleball games can't end tied, but this avoids a wrong answer.)
        return None


class ScrambleGame(models.Model):
    division = models.ForeignKey(Division, on_delete=models.CASCADE)
    round_number = models.PositiveIntegerField()
    # Position within the round: 1, 2, 3...
    game_number = models.PositiveIntegerField()
    # Side A partners (each player is a Team with only a captain)
    a1 = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='scramble_a1')
    a2 = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='scramble_a2')
    # Side B partners
    b1 = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='scramble_b1')
    b2 = models.ForeignKey(Team, on_delete=models.CASCADE, related_name='scramble_b2')
    court = models.PositiveIntegerField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    a_score = models.PositiveIntegerField(null=True, blank=True)
    b_score = models.PositiveIntegerField(null=True, blank=True)
    # Who entered (or last changed) the score. Empty for old scores.
    score_entered_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL,
                                         related_name='scramble_games_scored')

    def __str__(self):
        return f"Round {self.round_number}: {self.a1} and {self.a2} vs {self.b1} and {self.b2}"

    def date(self):
        # A scramble is one night: its division's week.
        return self.division.tournament.week_date(self.division.scramble_week)

    def winning_side(self):
        # 'a' or 'b' for the side with the higher score, or None until both scores are in.
        if self.a_score is None or self.b_score is None:
            return None
        if self.a_score > self.b_score:
            return 'a'
        if self.b_score > self.a_score:
            return 'b'
        return None

    def clean(self):
        # Pickleball games can't end tied, so refuse it everywhere (including /admin).
        if self.a_score is not None and self.a_score == self.b_score:
            raise ValidationError("Scores can't be tied.")


class Invite(models.Model):
    STATUS_CHOICES = [('pending', 'Waiting'), ('accepted', 'Accepted'), ('declined', 'Declined')]

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE)
    # The person being invited
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='invites')
    # The admin who sent it (kept empty if that account is deleted)
    invited_by = models.ForeignKey(User, null=True, on_delete=models.SET_NULL, related_name='invites_sent')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    date_added = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} to {self.tournament}"
