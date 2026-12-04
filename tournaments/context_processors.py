from .models import Invite


def inbox_count(request):
    # Adds the number of waiting invites to every page, for the "Inbox 2" link in the navbar.
    if not request.user.is_authenticated:
        return {}
    return {'inbox_count': Invite.objects.filter(user=request.user, status='pending').count()}
