from flask import Flask
from config import Config
from datetime import datetime

from app.extensions import db, login_manager, migrate
from app.main.routes import main_bp
from app.auth import auth_bp
from app.users.routes import users_bp
from app.books.routes import books_bp
from app.admin.routes import admin_bp

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # init extensions
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    login_manager.login_view = "auth.login"

    # ----------------------------
    # Context processors
    # ----------------------------
    @app.context_processor
    def inject_now():
        """
        Makes `now()` available in all templates.
        Usage: now()
        """
        return {"now": datetime.utcnow}

    # ----------------------------
    # Register blueprints
    # ----------------------------

    app.register_blueprint(main_bp, url_prefix="/")
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(users_bp, url_prefix="/users")
    app.register_blueprint(books_bp, url_prefix="/books")
    app.register_blueprint(admin_bp, url_prefix="/admin")

    return app
