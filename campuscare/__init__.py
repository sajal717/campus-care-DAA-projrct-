from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from dotenv import load_dotenv
import os

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message_category = 'warning'


def create_app(config_class=None):
    load_dotenv()
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    app = Flask(__name__, template_folder=os.path.join(base_dir, 'templates'), static_folder=os.path.join(base_dir, 'static'))
    if config_class is None:
        from config import Config
        app.config.from_object(Config)
    else:
        app.config.from_object(config_class)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    db.init_app(app)
    login_manager.init_app(app)

    from campuscare.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from campuscare.routes.auth import auth_bp
    from campuscare.routes.main import main_bp
    from campuscare.routes.student import student_bp
    from campuscare.routes.admin import admin_bp
    from campuscare.routes.technician import technician_bp
    from campuscare.routes.algorithms import algo_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp, url_prefix='/student')
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(technician_bp, url_prefix='/technician')
    app.register_blueprint(algo_bp, url_prefix='/algorithms')

    from campuscare.utils.helpers import seed_initial_data
    with app.app_context():
        db.create_all()
        seed_initial_data()

    return app


