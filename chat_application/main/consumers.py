import json
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import User
from .models import Message
from asgiref.sync import sync_to_async
from django.utils import timezone
from django.utils.timezone import localtime
class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        self.other_username = self.scope['url_route']['kwargs']['username']
        self.room_name = f'chat_{min(self.user.username, self.other_username)}_{max(self.user.username, self.other_username)}'
        await self.channel_layer.group_add(self.room_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.room_name, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
            message = data.get('message', '')
            event_type = data.get('event', 'message')

            if event_type == 'typing':
                await self.channel_layer.group_send(
                    self.room_name,
                    {'type': 'chat_typing', 'sender': self.user.username}
                )
                return

            receiver = await sync_to_async(User.objects.get)(username=self.other_username)
            msg_obj = await sync_to_async(Message.objects.create)(
                sender=self.user,
                receiver=receiver,
                content=message
            )

            timestamp = localtime(msg_obj.timestamp).isoformat()

            # Send message to chat room
            await self.channel_layer.group_send(
                self.room_name,
                {
                    'type': 'chat_message',
                    'message': message,
                    'sender': self.user.username,
                    'receiver': receiver.username,
                    'timestamp': timestamp,
                }
            )

            # Send notification to receiver
            await self.channel_layer.group_send(
                f'notify_{receiver.username}',
                {
                    'type': 'new_message',
                    'from': self.user.username,
                    'message': message,
                    'timestamp': timestamp
                }
            )
        except Exception as e:
            print(f"[ERROR] {e}")

    async def chat_message(self, event):
        await self.send(text_data=json.dumps({
            'event': 'message',
            'message': event['message'],
            'sender': event['sender'],
            'receiver': event['receiver'],
            'timestamp': event['timestamp'],
        }))

    async def chat_typing(self, event):
        await self.send(text_data=json.dumps({'event': 'typing', 'sender': event['sender']}))
