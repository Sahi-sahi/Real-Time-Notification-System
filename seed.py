from app import create_app
from models import db, User, Notification
import json

def seed():
    app = create_app()
    with app.app_context():
        db.drop_all()
        db.create_all()
        print("✅ Tables created")

        users = [
            User(username='alice', email='alice@example.com', email_notifications=True),
            User(username='bob', email='bob@example.com', email_notifications=False),
            User(username='charlie', email='charlie@example.com', email_notifications=True),
        ]
        for u in users:
            db.session.add(u)
        db.session.commit()
        print(f"✅ Created {len(users)} users")

        demo_notifs = [
            (1, 'Order Shipped', 'Your order #1042 has been shipped via FedEx.', 'order', 'normal', True),
            (1, 'Payment Received', 'We received your payment of $49.99.', 'info', 'low', False),
            (1, 'New Message', 'Support team replied to your ticket #889.', 'message', 'normal', False),
            (1, 'Critical Alert', 'Login from unknown device detected.', 'alert', 'critical', False),
            (2, 'System Maintenance', 'Scheduled downtime on Sunday 2-4 AM UTC.', 'system', 'high', False),
            (2, 'Order Delivered', 'Your order #998 has been delivered.', 'order', 'normal', True),
            (3, 'Welcome!', 'Welcome to NotifyOS. Your account is ready.', 'info', 'normal', True),
        ]

        for user_id, title, message, ntype, priority, is_read in demo_notifs:
            n = Notification(
                user_id=user_id,
                title=title,
                message=message,
                notification_type=ntype,
                priority=priority,
                is_read=is_read,
                data=json.dumps({})
            )
            db.session.add(n)

        db.session.commit()
        print(f"✅ Created {len(demo_notifs)} demo notifications")
        print("\n🚀 Done! Run: python app.py")

if __name__ == '__main__':
    seed()
