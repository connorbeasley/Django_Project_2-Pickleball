from django import forms
from django.contrib.auth.forms import UserCreationForm


class RegisterForm(UserCreationForm):
    # Declared here so they're required. Django's User model lets them be blank.
    first_name = forms.CharField(max_length=150)
    last_name = forms.CharField(max_length=150)

    class Meta(UserCreationForm.Meta):
        # UserCreationForm adds the two password boxes itself.
        fields = ['username', 'first_name', 'last_name']
