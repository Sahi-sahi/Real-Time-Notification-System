# NotifyOS — Real-Time Notification System

A production-ready push notification system built with Flask, Flask-SocketIO, SQLAlchemy, and a custom background task queue.

## Features

- ⚡ **WebSocket real-time push** — notifications delivered instantly without page refresh
- 🗄️ **Notification history & read status** — persisted in SQLite/PostgreSQL
- 📧 **Multi-channel dispatch** — in-app via WebSocket + email via Flask-Mail
- 🔧 **Background task queue** — custom thread-pool queue; no Celery/Redis needed
- 🎛️ **Live dashboard** — full UI to create users, send & browse notifications

---

## Project Structure

```
realtime-notifications/
├── app.py                  # Flask app factory + entry point
├── config.py               # All configuration
├── models.py               # SQLAlchemy models (User, Notification, TaskLog)
├── notification_service.py # Core business logic
├── socket_events.py        # WebSocket event handlers
├── task_queue.py           # Background task queue (thread-based)
├── seed.py                 # Seed demo data
├── requirements.txt
├── .env.example
├── routes/
│   ├── notifications.py    # REST API: /api/notifications/...
│   ├── users.py            # REST API: /api/users/...
│   └── dashboard.py        # Serves the HTML dashboard
└── templates/
    └── dashboard.html      # Full-featured live UI
```

---

## Setup & Run

### 1. Create and activate a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # macOS/Linux
venv\Scripts\activate           # Windows
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment (optional)

```bash
cp .env.example .env
# Edit .env to set email credentials, database URL, etc.
```

> Email is optional. Leave MAIL_USERNAME blank to disable email sending and use in-app only.

### 4. Seed the database with demo data

```bash
python seed.py
```

This creates 3 demo users (alice, bob, charlie) and sample notifications.

### 5. Start the server

```bash
python app.py
```

Open your browser at: **http://localhost:5000**

---

## REST API Reference

### Notifications

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/notifications/send` | Send a notification |
| GET | `/api/notifications/user/<id>` | Get user's notifications |
| PATCH | `/api/notifications/<id>/read` | Mark single as read |
| PATCH | `/api/notifications/user/<id>/read-all` | Mark all as read |
| DELETE | `/api/notifications/<id>` | Delete notification |
| POST | `/api/notifications/broadcast` | Send to all users |
| GET | `/api/notifications/queue/stats` | Task queue stats |

### Users

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/users/` | List all users |
| POST | `/api/users/` | Create user |
| GET | `/api/users/<id>` | Get user details |
| PATCH | `/api/users/<id>` | Update user |
| GET | `/api/users/online` | List online user IDs |

---

## WebSocket Events

### Client → Server

| Event | Payload | Description |
|-------|---------|-------------|
| `authenticate` | `{ user_id }` | Join user's private room |
| `mark_read` | `{ notification_id, user_id }` | Mark notification read |
| `mark_all_read` | `{ user_id }` | Mark all read |
| `ping_server` | `{ timestamp }` | Health check |

### Server → Client

| Event | Payload | Description |
|-------|---------|-------------|
| `new_notification` | notification object | New push notification |
| `notification_read` | `{ notification_id, unread_count }` | Confirmed read |
| `all_read` | `{ count, unread_count }` | All marked read |
| `system_alert` | `{ message }` | Broadcast to all |
| `authenticated` | `{ user_id, unread_count }` | Auth confirmed |

---

## Quick API Test (curl)

```bash
# Create a user
curl -X POST http://localhost:5000/api/users/ \
  -H "Content-Type: application/json" \
  -d '{"username":"dave","email":"dave@example.com"}'

# Send a notification
curl -X POST http://localhost:5000/api/notifications/send \
  -H "Content-Type: application/json" \
  -d '{"user_id":1,"title":"Hello!","message":"This is a test.","type":"info","priority":"normal"}'

# Broadcast to everyone
curl -X POST http://localhost:5000/api/notifications/broadcast \
  -H "Content-Type: application/json" \
  -d '{"title":"System Alert","message":"Maintenance in 5 minutes."}'
```

---

## Architecture

```
Browser (WebSocket + HTTP)
       │
       ▼
Flask-SocketIO ──► socket_events.py ──► DB reads (mark read, etc.)
       │
Flask REST API ──► notification_service.py
                        │
                        ├── Persist to DB (SQLAlchemy)
                        │
                        └── task_queue.enqueue()
                                │
                    ┌───────────┴────────────┐
                    Worker Thread 1     Worker Thread 2
                    ├── ws_push()        ├── send_email()
                    └── cleanup()        └── custom tasks
```

---

## Production Notes

- Replace SQLite with PostgreSQL for production
- Use `gunicorn` with `eventlet` worker: `gunicorn --worker-class eventlet -w 1 app:app`
- Set a strong `SECRET_KEY` via environment variable
- Use a proper SMTP service (SendGrid, Mailgun) instead of Gmail
- Add authentication/JWT to protect API endpoints
