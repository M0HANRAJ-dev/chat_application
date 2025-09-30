from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from .models import Message

def register_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)

            # --- Real-time broadcast to all users about new user ---
            try:
                from channels.layers import get_channel_layer
                from asgiref.sync import async_to_sync

                channel_layer = get_channel_layer()
                # Broadcast to all users
                async_to_sync(channel_layer.group_send)(
                    'notify_all',
                    {
                        'type': 'new_user',   # matches NotificationConsumer.new_user
                        'username': user.username
                    }
                )
            except Exception as e:
                print(f"[ERROR] Broadcasting new user: {e}")

            return redirect('user_list')
    else:
        form = UserCreationForm()
    return render(request, 'chat/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('user_list')
    else:
        form = AuthenticationForm()
    return render(request, 'chat/login.html', {'form': form})

def logout_view(request): 
    logout(request)
    return redirect('login')

@login_required
def user_list_view(request):
    users = User.objects.exclude(id=request.user.id)
    return render(request, 'chat/chat.html', {'users': users})

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Max, Q
from django.utils import timezone
from datetime import datetime
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from main.models import Message
from django.utils.timezone import localtime

@login_required
def chat_view(request, username=None):
    users = list(User.objects.exclude(id=request.user.id))

    for user in users:
        last_message = Message.objects.filter(
            Q(sender=user, receiver=request.user) | Q(sender=request.user, receiver=user)
        ).order_by('-timestamp').first()

        if last_message:
            user.last_message_text = last_message.content
            user.last_message_time = localtime(last_message.timestamp)  # convert to IST
        else:
            user.last_message_text = "Start a conversation"
            user.last_message_time = None

        user.unread_count = Message.objects.filter(sender=user, receiver=request.user, read=False).count()

    min_dt = timezone.make_aware(datetime(1970, 1, 1))
    users.sort(key=lambda u: u.last_message_time or min_dt, reverse=True)

    other_user = None
    messages = []

    if username:
        try:
            other_user = User.objects.get(username=username)
        except User.DoesNotExist:
            other_user = None

        if other_user:
            messages = Message.objects.filter(
                Q(sender=request.user, receiver=other_user) | Q(sender=other_user, receiver=request.user)
            ).order_by('timestamp')

            # Convert each message timestamp to IST for template
            for msg in messages:
                msg.local_time = localtime(msg.timestamp)

    return render(request, 'chat/chat.html', {
        'other_user': other_user,
        'messages': messages,
        'users': users
    })



@login_required
@require_POST
def mark_read(request, username):
    try:
        other_user = User.objects.get(username=username)
    except User.DoesNotExist:
        return JsonResponse({"error": "User not found"}, status=404)

    Message.objects.filter(sender=other_user, receiver=request.user, read=False).update(read=True)
    return JsonResponse({"status": "ok"})
