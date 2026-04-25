from flask import Blueprint, request, jsonify
import notification_service as svc
from task_queue import task_queue

notif_bp = Blueprint('notifications', __name__)


@notif_bp.route('/send', methods=['POST'])
def send_notification():
    """
    POST /api/notifications/send
    Body: { user_id, title, message, type?, priority?, data?, send_email? }
    """
    body = request.get_json()
    required = ['user_id', 'title', 'message']
    missing = [f for f in required if not body.get(f)]
    if missing:
        return jsonify({'error': f"Missing fields: {', '.join(missing)}"}), 400

    try:
        notif = svc.create_and_dispatch(
            user_id=body['user_id'],
            title=body['title'],
            message=body['message'],
            notification_type=body.get('type', 'info'),
            priority=body.get('priority', 'normal'),
            data=body.get('data'),
            send_email=body.get('send_email')
        )
        return jsonify({'success': True, 'notification': notif}), 201
    except ValueError as e:
        return jsonify({'error': str(e)}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@notif_bp.route('/user/<int:user_id>', methods=['GET'])
def get_notifications(user_id):
    """GET /api/notifications/user/<user_id>?unread_only=false&limit=50&offset=0"""
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    limit = min(int(request.args.get('limit', 50)), 200)
    offset = int(request.args.get('offset', 0))
    result = svc.get_user_notifications(user_id, unread_only, limit, offset)
    return jsonify(result)


@notif_bp.route('/<int:notif_id>/read', methods=['PATCH'])
def mark_read(notif_id):
    """PATCH /api/notifications/<id>/read  Body: { user_id }"""
    user_id = request.get_json().get('user_id')
    if not user_id:
        return jsonify({'error': 'user_id required'}), 400
    ok = svc.mark_notification_read(notif_id, user_id)
    if not ok:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'success': True})


@notif_bp.route('/user/<int:user_id>/read-all', methods=['PATCH'])
def mark_all_read(user_id):
    """PATCH /api/notifications/user/<user_id>/read-all"""
    count = svc.mark_all_read(user_id)
    return jsonify({'success': True, 'marked_read': count})


@notif_bp.route('/<int:notif_id>', methods=['DELETE'])
def delete_notification(notif_id):
    """DELETE /api/notifications/<id>  Body: { user_id }"""
    user_id = request.get_json().get('user_id')
    ok = svc.delete_notification(notif_id, user_id)
    if not ok:
        return jsonify({'error': 'Not found'}), 404
    return jsonify({'success': True})


@notif_bp.route('/broadcast', methods=['POST'])
def broadcast():
    """POST /api/notifications/broadcast  Body: { title, message }"""
    body = request.get_json()
    count = svc.broadcast_system_alert(
        message=body.get('message', 'System update'),
        title=body.get('title', 'System Alert')
    )
    return jsonify({'success': True, 'sent_to': count})


@notif_bp.route('/cleanup', methods=['POST'])
def cleanup():
    """POST /api/notifications/cleanup  Trigger background cleanup of old notifications."""
    days = request.get_json().get('days', 30)
    task_id = task_queue.enqueue('cleanup', svc.cleanup_old_notifications, days)
    return jsonify({'success': True, 'task_id': task_id})


@notif_bp.route('/queue/stats', methods=['GET'])
def queue_stats():
    """GET /api/notifications/queue/stats"""
    return jsonify(task_queue.get_stats())
