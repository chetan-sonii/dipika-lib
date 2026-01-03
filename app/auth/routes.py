# app/auth/routes.py
from urllib.parse import urlparse

from cffi.cffi_opcode import PRIM_INT
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user
from werkzeug.security import check_password_hash, generate_password_hash

from . import auth_bp
from .forms import LoginForm, RegisterForm
from app.models import User
from app.extensions import db


def _redirect_by_role(user):
    """
    Centralized role-based redirect logic.
    Admin -> admin dashboard
    Member -> user dashboard
    """
    if user.is_admin():
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("users.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if not user or not check_password_hash(user.password_hash, form.password.data):
            flash("Invalid email or password", "danger")
            return render_template("auth/login.html", form=form)

        login_user(user)
        flash("Logged in successfully", "success")

        # Safe next handling
        next_page = request.args.get("next")
        if next_page:
            parsed = urlparse(next_page)
            # only allow relative redirects
            if parsed.netloc == "":
                return redirect(next_page)

        return _redirect_by_role(user)

    return render_template("auth/login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    print("4")
    if current_user.is_authenticated:
        return _redirect_by_role(current_user)

    form = RegisterForm()
    if form.validate_on_submit():
        email_clean = form.email.data.strip().lower()
        # check duplicate
        existing = User.query.filter_by(email=email_clean).first()
        if existing:
            flash("Email already registered. Try logging in.", "warning")
            return render_template("auth/login.html", form=form)
        # create user
        hashed = generate_password_hash(form.password.data)
        user = User(
            name=form.name.data.strip(),
            email=email_clean,
            password_hash=hashed,
            phone=form.phone.data.strip() if form.phone.data else None,
            address=form.address.data.strip() if form.address.data else None,
        )
        print("3")
        db.session.add(user)
        db.session.commit()
        print("2")
        # auto-login after registration
        login_user(user)
        flash("Account created and logged in.", "success")
        print("1")
        return redirect(url_for("users.dashboard"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/logout")
def logout():
    logout_user()
    flash("You have been logged out", "info")
    return redirect(url_for("main.index"))
