from functools import wraps
from flask_login import current_user
from flask import abort


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if not current_user.is_admin():
            abort(403)
        return view_func(*args, **kwargs)
    return wrapper
