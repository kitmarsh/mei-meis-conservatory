"""Mei Mei Conservatory: Flask app for employee login, shifts, and animals.

Configuration comes from environment variables (or a local .env file):
  DATABASE_URL  Postgres connection string (required)
  SECRET_KEY    Long random string for signing sessions (required)
  APP_ENV       Set to "production" on the host; leave unset locally
"""

import os
from datetime import date, datetime, timedelta

from dotenv import load_dotenv
from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_bcrypt import Bcrypt
from flask_login import (
    LoginManager,
    UserMixin,
    current_user,
    login_required,
    login_user,
    logout_user,
)
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import InputRequired, Length

from backend.alchemyBase import EmployeeShift

load_dotenv()  # No-op when there is no .env file (e.g. on the host).

# --------------------------------------------------------------------------
# App configuration
# --------------------------------------------------------------------------

IS_PRODUCTION = os.environ.get('APP_ENV') == 'production'


def _require_env(name):
    """Return an environment variable or fail with a clear message."""
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(
            f'{name} is not set. Add it to .env locally, or to the '
            'environment settings on your host.')
    return value


database_url = _require_env('DATABASE_URL')
# Some hosts hand out the legacy "postgres://" scheme; SQLAlchemy needs
# "postgresql://".
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)

app = Flask(__name__, template_folder='frontend', static_folder='frontend')
app.config.update(
    SQLALCHEMY_DATABASE_URI=database_url,
    # Neon closes idle connections; this avoids "connection closed" errors.
    SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True, 'pool_recycle': 300},
    SECRET_KEY=_require_env('SECRET_KEY'),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    # Secure cookies only work over HTTPS, so enable them on the host only.
    SESSION_COOKIE_SECURE=IS_PRODUCTION,
)

if IS_PRODUCTION:
    # The host terminates HTTPS and forwards requests; trust its headers so
    # url_for and cookies see the real scheme and host.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

bcrypt = Bcrypt(app)
csrf = CSRFProtect(app)
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@login_manager.unauthorized_handler
def unauthorized():
    """Send JSON 401 to API calls and a login redirect to page requests."""
    if request.path.startswith('/api/'):
        return jsonify(error='unauthorized'), 401
    return redirect(url_for('login'))


# --------------------------------------------------------------------------
# Models
# --------------------------------------------------------------------------

class Employee(db.Model, UserMixin):
    """An employee who can log in."""

    __tablename__ = 'Employees'

    employee_id = db.Column(db.Integer, primary_key=True)
    login_username = db.Column(db.String, unique=True, nullable=False)
    login_password = db.Column(db.String, nullable=False)
    employee_name = db.Column(db.String)
    phone_number = db.Column(db.String)
    email = db.Column(db.String)
    employee_type = db.Column(db.String)
    employee_availability = db.Column(db.String)

    def get_id(self):
        """Return the ID Flask-Login stores in the session."""
        return str(self.employee_id)


@login_manager.user_loader
def load_user(user_id):
    """Load the logged-in employee from the session's user ID."""
    return db.session.get(Employee, int(user_id))


# --------------------------------------------------------------------------
# Forms
# --------------------------------------------------------------------------

class LoginForm(FlaskForm):
    """Username and password form for the login page."""

    username = StringField(
        validators=[InputRequired(), Length(min=4, max=20)],
        render_kw={'placeholder': 'Username'},
    )
    password = PasswordField(
        validators=[InputRequired(), Length(min=8, max=20)],
        render_kw={'placeholder': 'Password'},
    )
    submit = SubmitField('Login')


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _format_time(moment):
    """Format a datetime as '7:00 AM' (no leading zero)."""
    return moment.strftime('%I:%M %p').lstrip('0')


def shift_times(shift):
    """Return (start, end) as '7:00 AM' strings.

    End is None if the start time cannot be parsed. Duration is in hours.
    """
    try:
        start = datetime.strptime(shift.start_time, '%H:%M')
    except (ValueError, TypeError):
        return shift.start_time, None
    end = start + timedelta(hours=float(shift.duration or 0))
    return _format_time(start), _format_time(end)


def parse_shift_date(value):
    """Parse an 'MM/DD/YYYY' string into a date, or None if invalid."""
    try:
        return datetime.strptime(value, '%m/%d/%Y').date()
    except (ValueError, TypeError):
        return None


def _password_matches(stored_hash, candidate):
    """Check a password against a bcrypt hash; False if the hash is invalid."""
    try:
        return bcrypt.check_password_hash(stored_hash, candidate)
    except ValueError:
        return False


# --------------------------------------------------------------------------
# Routes: public and authentication
# --------------------------------------------------------------------------

@app.route('/')
def index():
    """Landing page."""
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Show the login form and log the employee in on valid credentials."""
    form = LoginForm()
    if form.validate_on_submit():
        user = Employee.query.filter_by(
            login_username=form.username.data).first()
        if user and _password_matches(user.login_password,
                                      form.password.data):
            login_user(user)
            return redirect(url_for('home'))
        flash('Invalid username or password.')
    return render_template('login.html', form=form)


@app.route('/logout', methods=['POST'])
@login_required
def logout():
    """Log the employee out (POST only, CSRF-protected)."""
    logout_user()
    flash('You have been logged out.')
    return redirect(url_for('login'))


# --------------------------------------------------------------------------
# Routes: pages
# --------------------------------------------------------------------------

@app.route('/home')
@login_required
def home():
    """Dashboard: the employee's next shift, habitat, and featured animal."""
    today = date.today()
    all_shifts = db.session.execute(
        select(EmployeeShift)
        .where(EmployeeShift.employee_id == current_user.employee_id)
    ).scalars().all()

    upcoming = []
    for candidate in all_shifts:
        shift_day = parse_shift_date(candidate.date)
        if shift_day and shift_day >= today:
            upcoming.append((shift_day, candidate.start_time, candidate))
    upcoming.sort(key=lambda item: (item[0], item[1]))

    shift = shift_date = None
    if upcoming:
        shift_date, _, shift = upcoming[0]

    habitat = animal = None
    shift_start = shift_end = None
    if shift:
        habitat = shift.habitat
        shift_start, shift_end = shift_times(shift)
        if habitat and habitat.animals:
            animal = sorted(habitat.animals, key=lambda a: a.animal_id)[0]

    return render_template(
        'home.html',
        shift=shift,
        shift_date=shift_date,
        is_today=(shift_date == today),
        shift_start=shift_start,
        shift_end=shift_end,
        habitat=habitat,
        animal=animal,
    )


@app.route('/schedule')
@login_required
def schedule():
    """Monthly calendar page; shifts are loaded via /api/my-shifts."""
    return render_template('schedule.html')


@app.route('/animals')
@login_required
def animals():
    """Animal directory page."""
    return render_template('animals.html')


@app.route('/swaps')
@login_required
def swaps():
    """Shift swap page."""
    return render_template('swaps.html')


# --------------------------------------------------------------------------
# Routes: JSON API
# --------------------------------------------------------------------------

@app.route('/api/my-shifts')
@login_required
def my_shifts():
    """Return the logged-in employee's shifts, optionally for one month.

    Query params: year (e.g. 2026) and month (1-12). Dates are returned
    in ISO format (YYYY-MM-DD).
    """
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)

    rows = db.session.execute(
        select(EmployeeShift)
        .where(EmployeeShift.employee_id == current_user.employee_id)
    ).scalars().all()

    shifts = []
    for row in rows:
        shift_day = parse_shift_date(row.date)
        if not shift_day:
            continue
        if year and month and (shift_day.year, shift_day.month) != (year, month):
            continue
        start, end = shift_times(row)
        habitat = row.habitat
        shifts.append({
            'id': row.shift_id,
            'date': shift_day.isoformat(),
            'start': start,
            'end': end,
            'habitat': habitat.habitat_name if habitat else None,
            'habitat_id': row.habitat_id,
            'animals': (
                [a.name for a in sorted(habitat.animals,
                                        key=lambda a: a.animal_id)]
                if habitat else []),
        })
    return jsonify(shifts)


# --------------------------------------------------------------------------
# Entry point (local development only; the host runs `gunicorn app:app`)
# --------------------------------------------------------------------------

if __name__ == '__main__':
    # To create tables on a fresh database, run once:
    #     with app.app_context():
    #         db.create_all()
    app.run(debug=not IS_PRODUCTION, port=5001)