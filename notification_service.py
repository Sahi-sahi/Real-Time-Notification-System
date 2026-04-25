import json
import logging
from datetime import datetime, timedelta
from flask_mail import Message

from models import db, User, Notification
from task_queue import task_queue

logger = logging.getLogger(__name__)

NOTIFICATION_TYPES = {'order', 'message', 'system', 'alert', 'info'}
PRIORITY_LEVELS = {'low', 'normal', 'high', 'critical'}
PRIORITY_EMAIL_THRESHOLD = {'low': False, 'normal': True, 'high': True, 'critical': True}

logger = logging.getLogger(__name__)

# ─── Notification Types & Priority ───────────────────────────────────────────

NOTIFICATION_TYPES = {'order', 'message', 'system', 'alert', 'info'}
PRIORITY_LEVELS = {'low', 'normal', 'high', 'critical'}

PRIORITY_EMAIL_THRESHOLD = {'low': False, 'normal': True, 'high': True, 'critical': True}


# ─── Core Service ─────────────────────────────────────────────────────────────

def create_and_dispatch(
    user_id: int,
    title: str,
    message: str,
    notification_type: str = 'info',
    priority: str = 'normal',
    data: dict = None,
    send_email: bool = None
) -> dict:
    """
    Main entry point: creates notification in DB, pushes via WebSocket,
    and optionally queues an email — all non-blocking.
    """
    # Validate
    if notification_type not in NOTIFICATION_TYPES:
        notification_type = 'info'
    if priority not in PRIORITY_LEVELS:
        priority = 'normal'

    user = User.query.get(user_id)
    if not user:
        raise ValueError(f"User {user_id} not found")

    # Persist to DB
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        notification_type=notification_type,
        priority=priority,
        data=json.dumps(data or {})
    )
    db.session.add(notif)
    db.session.commit()
    logger.info(f"💾 Notification #{notif.id} saved for user {user_id}")

    notif_dict = notif.to_dict()

    # Push via WebSocket (non-blocking, instant)
    task_queue.enqueue(
        'ws_push',
        _task_ws_push,
        user_id=user_id,
        notification=notif_dict
    )

    # Send email if appropriate
    should_email = send_email if send_email is not None else (
        user.email_notifications and PRIORITY_EMAIL_THRESHOLD.get(priority, False)
    )
    if should_email:
        task_queue.enqueue(
            'send_email',
            _task_send_email,
            notification_id=notif.id,
            user_email=user.email,
            username=user.username,
            title=title,
            message=message,
            priority=priority
        )

    return notif_dict


def get_user_notifications(user_id: int, unread_only: bool = False, limit: int = 50, offset: int = 0) -> dict:
    query = Notification.query.filter_by(user_id=user_id)
    if unread_only:
        query = query.filter_by(is_read=False)
    total = query.count()
    notifications = query.order_by(Notification.created_at.desc()).offset(offset).limit(limit).all()
    unread_count = Notification.query.filter_by(user_id=user_id, is_read=False).count()
    return {
        'notifications': [n.to_dict() for n in notifications],
        'total': total,
        'unread_count': unread_count,
        'limit': limit,
        'offset': offset
    }


def mark_notification_read(notification_id: int, user_id: int) -> bool:
    notif = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not notif:
        return False
    notif.mark_read()
    db.session.commit()
    return True


def mark_all_read(user_id: int) -> int:
    updated = Notification.query.filter_by(user_id=user_id, is_read=False).all()
    for n in updated:
        n.mark_read()
    db.session.commit()
    return len(updated)


def delete_notification(notification_id: int, user_id: int) -> bool:
    notif = Notification.query.filter_by(id=notification_id, user_id=user_id).first()
    if not notif:
        return False
    db.session.delete(notif)
    db.session.commit()
    return True


def cleanup_old_notifications(days: int = 30) -> int:
    """Remove old read notifications (called by background task)."""
    cutoff = datetime.utcnow() - timedelta(days=days)
    old = Notification.query.filter(
        Notification.is_read == True,
        Notification.created_at < cutoff
    ).all()
    count = len(old)
    for n in old:
        db.session.delete(n)
    db.session.commit()
    logger.info(f"🧹 Cleaned up {count} old notifications")
    return count


def broadcast_system_alert(message: str, title: str = "System Alert"):
    """Send a notification to every user in the system."""
    from socket_events import push_system_broadcast
    users = User.query.all()
    count = 0
    for user in users:
        try:
            create_and_dispatch(
                user_id=user.id,
                title=title,
                message=message,
                notification_type='system',
                priority='high',
                send_email=False
            )
            count += 1
        except Exception as e:
            logger.error(f"Broadcast to user {user.id} failed: {e}")
    push_system_broadcast(message)
    return count


# ─── Background Task Functions ────────────────────────────────────────────────

def _task_ws_push(user_id: int, notification: dict):
    """Background task: push notification via WebSocket."""
    push_notification_to_user(user_id, notification)


def _task_send_email(notification_id: int, user_email: str, username: str,
                     title: str, message: str, priority: str):
    """Background task: send email notification."""
    try:
        priority_badge = {'critical': '🚨', 'high': '⚠️', 'normal': '📬', 'low': '📭'}.get(priority, '📬')
        subject = f"{priority_badge} [{priority.upper()}] {title}"

        html_body = f"""
        <html><body style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
            <div style="background: #1a1a2e; color: white; padding: 20px; border-radius: 8px 8px 0 0;">
                <h2 style="margin: 0;">🔔 Notification</h2>
            </div>
            <div style="background: #f8f9fa; padding: 20px; border-radius: 0 0 8px 8px; border: 1px solid #dee2e6;">
                <p>Hello <strong>{username}</strong>,</p>
                <div style="background: white; padding: 16px; border-left: 4px solid #6c63ff; border-radius: 4px; margin: 16px 0;">
                    <h3 style="margin: 0 0 8px 0; color: #1a1a2e;">{title}</h3>
                    <p style="margin: 0; color: #555;">{message}</p>
                </div>
                <p style="color: #888; font-size: 12px;">Priority: {priority.upper()} | Notification #{notification_id}</p>
            </div>
        </body></html>
        """

        msg = Message(subject=subject, recipients=[user_email], html=html_body)
        from app import mail
        mail.send(msg)

        # Update email sent flag
        notif = Notification.query.get(notification_id)
        if notif:
            notif.is_email_sent = True
            db.session.commit()

        logger.info(f"📧 Email sent to {user_email} for notification #{notification_id}")
        return {'sent': True, 'email': user_email}

    except Exception as e:
        logger.error(f"📧 Email failed for {user_email}: {e}")
        raise
