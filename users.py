from flask import Blueprint, request, jsonify
from app import db
from models import User
from socket_events import get_online_users

user_bp = Blueprint('users', __name__)


@user_bp.route('/', methods=['GET'])
def list_users():
    users = User.query.all()
    online = get_online_users()
    result = []
    for u in users:
        d = u.to_dict()
        d['is_online'] = u.id in online
        result.append(d)
    return jsonify({'users': result, 'total': len(result)})


@user_bp.route('/', methods=['POST'])
def create_user():
    body = request.get_json()
    if not body.get('username') or not body.get('email'):
        return jsonify({'error': 'username and email required'}), 400

    if User.query.filter_by(username=body['username']).first():
        return jsonify({'error': 'Username already exists'}), 409

    user = User(
        username=body['username'],
        email=body['email'],
        email_notifications=body.get('email_notifications', True)
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({'success': True, 'user': user.to_dict()}), 201


@user_bp.route('/<int:user_id>', methods=['GET'])
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    d = user.to_dict()
    d['is_online'] = user_id in get_online_users()
    return jsonify(d)


@user_bp.route('/<int:user_id>', methods=['PATCH'])
def update_user(user_id):
    user = User.query.get_or_404(user_id)
    body = request.get_json()
    if 'email_notifications' in body:
        user.email_notifications = body['email_notifications']
    if 'email' in body:
        user.email = body['email']
    db.session.commit()
    return jsonify({'success': True, 'user': user.to_dict()})


@user_bp.route('/online', methods=['GET'])
def online_users():
    return jsonify({'online_user_ids': get_online_users(), 'count': len(get_online_users())})
