from flask_socketio import emit, join_room, leave_room
from flask import request
import logging
from models import db, User, Notification

logger = logging.getLogger(__name__)

connected_users = {}


@staticmethod
def get_socketio():
    from app import socketio
    return socketio


def register_events(socketio):

    @socketio.on('connect')
    def on_connect():
        logger.info(f"Client connected: {request.sid}")
        emit('connected', {'message': 'Connected to notification server', 'sid': request.sid})

    @socketio.on('disconnect')
    def on_disconnect():
        user_id = _get_user_by_sid(request.sid)
        if user_id:
            connected_users.pop(user_id, None)
            logger.info(f"User {user_id} disconnected")

    @socketio.on('authenticate')
    def on_authenticate(data):
        user_id = data.get('user_id')
        if not user_id:
            emit('error', {'message': 'user_id required'})
            return
        user = User.query.get(user_id)
        if not user:
            emit('error', {'message': f'User {user_id} not found'})
            return
        room = f"user_{user_id}"
        join_room(room)
        connected_users[user_id] = request.sid
        unread_count = Notification.query.filter_by(user_id=user_id, is_read=False).count()
        emit('authenticated', {
            'user_id': user_id,
            'room': room,
            'unread_count': unread_count,
            'message': f'Welcome {user.username}!'
        })

    @socketio.on('mark_read')
    def on_mark_read(data):
        notif_id = data.get('notification_id')
        user_id = data.get('user_id')
        notif = Notification.query.filter_by(id=notif_id, user_id=user_id).first()
        if notif:
            notif.mark_read()
            db.session.commit()
            unread_count = Notification.query.filter_by(user_id=user_id, is_read=False).count()
            emit('notification_read', {
                'notification_id': notif_id,
                'unread_count': unread_count
            })

    @socketio.on('mark_all_read')
    def on_mark_all_read(data):
        user_id = data.get('user_id')
        if not user_id:
            return
        updated = Notification.query.filter_by(user_id=user_id, is_read=False).all()
        for n in updated:
            n.mark_read()
        db.session.commit()
        emit('all_read', {
            'user_id': user_id,
            'count': len(updated),
            'unread_count': 0
        })

    @socketio.on('ping_server')
    def on_ping(data):
        emit('pong', {'timestamp': data.get('timestamp'), 'server': 'ok'})


def push_notification_to_user(user_id, notification_data):
    from app import socketio
    room = f"user_{user_id}"
    socketio.emit('new_notification', notification_data, room=room)


def push_system_broadcast(message, event_type='system_alert'):
    from app import socketio
    socketio.emit(event_type, {'message': message, 'broadcast': True})


def get_online_users():
    return list(connected_users.keys())


def _get_user_by_sid(sid):
    for uid, s in connected_users.items():
        if s == sid:
            return uid
    return None