from flask import Flask
from flask_socketio import SocketIO
from flask_mail import Mail
from config import Config

socketio = SocketIO(cors_allowed_origins="*", async_mode='threading')
mail = Mail()

def create_app():
    app = Flask(__name__, template_folder='templates')
    app.config.from_object(Config)

    from models import db
    db.init_app(app)
    socketio.init_app(app)
    mail.init_app(app)
    from socket_events import register_events  
    register_events(socketio)   
    

    from routes.notifications import notif_bp
    from routes.users import user_bp
    from routes.dashboard import dash_bp

    app.register_blueprint(notif_bp, url_prefix='/api/notifications')
    app.register_blueprint(user_bp, url_prefix='/api/users')
    app.register_blueprint(dash_bp)

    with app.app_context():
        db.create_all()

    return app

if __name__ == '__main__':
    app = create_app()
    print("🚀 Real-Time Notification Server running on http://localhost:5000")
    socketio.run(app, host='0.0.0.0', port=5000, debug=False, allow_unsafe_werkzeug=True)