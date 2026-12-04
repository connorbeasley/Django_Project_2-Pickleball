from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm


def log_out(request):
    # Only log out on POST, so a link or image on another site can't log people out.
    if request.method == 'POST':
        logout(request)
        return render(request, 'registration/logged_out.html')
    return redirect('tournaments:index')


def register(request):
    if request.method != 'POST':
        form = UserCreationForm()
    else:
        form = UserCreationForm(data=request.POST)

        if form.is_valid():
            new_user = form.save()

            login(request, new_user)
            return redirect('tournaments:index')

    context = {'form': form}
    return render(request, 'registration/register.html', context)