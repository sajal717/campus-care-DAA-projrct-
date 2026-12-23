from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from campuscare import db
from campuscare.models import User, Department

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(f'{current_user.role}.dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password) and user.is_active:
            login_user(user)
            next_url = request.args.get('next')
            return redirect(next_url or url_for(f'{user.role}.dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('auth/login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for(f'{current_user.role}.dashboard'))
    departments = Department.query.order_by(Department.name).all()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        department_id = request.form.get('department_id')
        phone = request.form.get('phone', '').strip()

        if not all([name, email, password, department_id]):
            flash('Please fill in all required fields.', 'danger')
            return render_template('auth/register.html', departments=departments)
        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html', departments=departments)
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return render_template('auth/register.html', departments=departments)
        if User.query.filter_by(email=email).first():
            flash('An account with this email already exists.', 'danger')
            return render_template('auth/register.html', departments=departments)

        user = User(name=name, email=email, role='student', department_id=int(department_id), phone=phone)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Account created successfully. Please sign in.', 'success')
        return redirect(url_for('auth.login'))
    return render_template('auth/register.html', departments=departments)

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been signed out.', 'info')
    return redirect(url_for('main.index'))
