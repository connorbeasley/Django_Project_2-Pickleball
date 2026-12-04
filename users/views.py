from django.shortcuts import render, redirect
from django.contrib.auth import login, logout

from .forms import RegisterForm


def log_out(request):
    # Only log out on POST, so a link or image on another site can't log people out.
    if request.method == 'POST':
        logout(request)
        return render(request, 'registration/logged_out.html')
    return redirect('tournaments:index')


def register(request):
    if request.method != 'POST':
        form = RegisterForm()
    else:
        form = RegisterForm(data=request.POST)

        if form.is_valid():
            new_user = form.save()

            login(request, new_user)
            return redirect('tournaments:index')

    context = {'form': form}
    return render(request, 'registration/register.html', context)