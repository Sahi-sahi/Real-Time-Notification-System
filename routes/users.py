from flask import Blueprint, request, jsonify
from models import db, User

user_bp = Blueprint('users', __name__)

def get_online_users():
    try:
        from socket_events import get_online_users as _get
        return _get()
    except:
        return []

@user_bp.route('/', methods=['GET'])
def list_users():
    try:
        users = User.query.all()
        online = get_online_users()
        result = []
        for u in users:
            d = u.to_dict()
            d['is_online'] = u.id in online
            result.append(d)
        return jsonify({'users': result, 'total': len(result)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@user_bp.route('/', methods=['POST'])
def create_user():
    try:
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
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@user_bp.route('/<int:user_id>', methods=['GET'])
def get_user(user_id):
    try:
        user = User.query.get_or_404(user_id)
        d = user.to_dict()
        d['is_online'] = user_id in get_online_users()
        return jsonify(d)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@user_bp.route('/<int:user_id>', methods=['PATCH'])
def update_user(user_id):
    try:
        user = User.query.get_or_404(user_id)
        body = request.get_json()
        if 'email_notifications' in body:
            user.email_notifications = body['email_notifications']
        if 'email' in body:
            user.email = body['email']
        db.session.commit()
        return jsonify({'success': True, 'user': user.to_dict()})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@user_bp.route('/online', methods=['GET'])
def online_users():
    try:
        online = get_online_users()
        return jsonify({'online_user_ids': online, 'count': len(online)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500