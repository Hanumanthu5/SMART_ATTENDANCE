import os
import sys

SOCKETIO_ASYNC_MODE = 'threading'

# Allow `from app import ...` imports to work when running `python app.py`.
if __name__ == '__main__':
    sys.modules.setdefault('app', sys.modules[__name__])

# eventlet is incompatible with Python 3.13; fall back to threading mode.
if sys.version_info < (3, 13):
    import eventlet
    eventlet.monkey_patch()
    SOCKETIO_ASYNC_MODE = 'eventlet'

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_bcrypt import Bcrypt
from flask_cors import CORS
from flask_socketio import SocketIO
from flask_migrate import Migrate
from dotenv import load_dotenv

load_dotenv()

db = SQLAlchemy()
login_manager = LoginManager()
bcrypt = Bcrypt()
socketio = SocketIO()
migrate = Migrate()

def create_app():
    app = Flask(
        __name__,
        template_folder='frontend/templates',
        static_folder='frontend/static'
    )

    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///attendance.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.getenv('UPLOAD_FOLDER', 'frontend/static/uploads')
    app.config['MAX_CONTENT_LENGTH'] = int(os.getenv('MAX_CONTENT_LENGTH', 16777216))
    app.config['FACE_MATCH_THRESHOLD'] = float(os.getenv('FACE_MATCH_THRESHOLD', 0.5))

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    bcrypt.init_app(app)
    CORS(app)
    socketio.init_app(app, cors_allowed_origins="*", async_mode=SOCKETIO_ASYNC_MODE)
    migrate.init_app(app, db)

    login_manager.login_view = 'auth.login'
    login_manager.login_message_category = 'info'

    from backend.models import User
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from backend.routes.auth import auth_bp
    from backend.routes.admin import admin_bp
    from backend.routes.student import student_bp
    from backend.routes.scanner import scanner_bp
    from backend.routes.attendance import attendance_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(student_bp, url_prefix='/student')
    app.register_blueprint(scanner_bp, url_prefix='/scanner')
    app.register_blueprint(attendance_bp, url_prefix='/attendance')

    with app.app_context():
        db.create_all()
        _seed_admin(app)
        from backend.utils.scheduler import start_scheduler
        start_scheduler(app)

    return app

def _seed_admin(app):
    from backend.models import User
    admin_email = os.getenv('ADMIN_EMAIL', 'admin@college.edu')
    if not User.query.filter_by(email=admin_email).first():
        admin = User(
            email=admin_email,
            name='Administrator',
            role='admin'
        )
        admin.set_password(os.getenv('ADMIN_PASSWORD', 'Admin@1234'))
        db.session.add(admin)
        db.session.commit()
        print(f"[INIT] Admin created: {admin_email}")

app = create_app()

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
