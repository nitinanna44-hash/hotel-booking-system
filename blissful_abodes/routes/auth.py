"""Authentication routes: registration, login, logout, and role redirects."""

from __future__ import annotations

import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from services.dynamodb_service import db_service

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _redirect_for_role(role: str):
    if role == "Administrator":
        return redirect(url_for("admin.dashboard"))
    if role == "Staff":
        return redirect(url_for("staff.dashboard"))
    return redirect(url_for("guest.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return _redirect_for_role(session.get("role", "Guest"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""

        if not email or not password:
            flash("Please enter both your email address and password.", "danger")
            return render_template("login.html")

        user = db_service.get_user_by_email(email)
        if not user or not check_password_hash(user.get("password_hash", ""), password):
            flash("Invalid email or password. Please verify your credentials.", "danger")
            return render_template("login.html")

        if not user.get("is_active", True):
            flash("This account has been deactivated. Please contact Blissful Abodes administration.", "danger")
            return render_template("login.html")

        session.clear()
        session.permanent = True
        session["user_id"] = user["user_id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        session["role"] = user.get("role", "Guest")

        flash(f"Welcome back, {user['full_name']}.", "success")
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return _redirect_for_role(session["role"])

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return _redirect_for_role(session.get("role", "Guest"))

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        address = (request.form.get("address") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if len(full_name) < 2:
            flash("Please enter your full name.", "danger")
            return render_template("register.html")
        if not EMAIL_RE.match(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html")
        if len(password) < 8:
            flash("Password must be at least 8 characters long.", "danger")
            return render_template("register.html")
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html")

        if db_service.get_user_by_email(email):
            flash("An account with this email address already exists.", "warning")
            return render_template("register.html")

        user = db_service.create_user(
            {
                "full_name": full_name,
                "email": email,
                "phone": phone,
                "address": address,
                "role": "Guest",
                "loyalty_tier": "Pearl Member",
                "password_hash": generate_password_hash(password),
                "is_active": True,
            }
        )

        session.clear()
        session.permanent = True
        session["user_id"] = user["user_id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        session["role"] = "Guest"

        flash("Your Blissful Abodes account has been created. Welcome!", "success")
        return redirect(url_for("guest.dashboard"))

    return render_template("register.html")


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been securely signed out.", "info")
    return redirect(url_for("rooms.index"))
