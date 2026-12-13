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
from werkzeug.utils import secure_filename
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import InputRequired, Length

from backend.alchemyBase import (
    EmployeeShift,
    ShiftSwap,
    Animal,
    Habitat,
    FeedingSchedule,
)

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

    all_animals = db.session.execute(
        select(Animal).order_by(Animal.animal_id)
    ).scalars().all()

    return render_template(
        'animals.html',
        animals=all_animals
    )


@app.route('/api/animals/<int:animal_id>', methods=['POST'])
@login_required
def update_animal(animal_id):

    animal = db.session.get(Animal, animal_id)

    if animal is None:
        return jsonify(error='Animal not found.'), 404

    name = request.form.get('name', '').strip()
    species = request.form.get('species', '').strip()
    habitat_id = request.form.get('habitat_id', type=int)
    feeding_schedule_id = request.form.get('feeding_schedule',type=int)    
    care_notes = request.form.get('care_notes', '').strip()

    if not name or not species or not habitat_id:
        return jsonify(error='Name, species and habitat are required.'), 400

    habitat = db.session.get(Habitat, habitat_id)

    if habitat is None:
        return jsonify(error='Invalid habitat.'), 400

    animal.name = name
    animal.species = species
    animal.habitat_id = habitat_id
    animal.feeding_schedule = feeding_schedule
    animal.feeding_schedule_id = feeding_schedule_id

    photo = request.files.get('photo')

    if feeding_schedule_id:
        schedule = db.session.get(
            FeedingSchedule,
            feeding_schedule_id
        )
        if schedule is None:
            return jsonify(error='Invalid feeding schedule.'), 400

    if schedule is None:
        return jsonify(error='Invalid feeding schedule.'), 400

    if photo and photo.filename:
        filename = secure_filename(photo.filename)

        if not filename:
            return jsonify(error='Invalid image filename.'), 400

        extension = os.path.splitext(filename)[1].lower()

        if extension not in ('.jpg', '.jpeg', '.png', '.webp', '.gif'):
            return jsonify(error='Unsupported image format.'), 400

        image_folder = os.path.join(app.static_folder, 'images')
        os.makedirs(image_folder, exist_ok=True)

        new_filename = f'animal_{animal_id}{extension}'
        photo.save(os.path.join(image_folder, new_filename))

        animal.image_filename = new_filename

    if animal.animal_needs:
        animal.animal_needs[0].care_instructions = care_notes

    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception('Could not update animal')
        return jsonify(error='Could not save animal changes.'), 500

    return jsonify(
        message='Animal updated successfully.',
        id=animal.animal_id,
        name=animal.name,
        species=animal.species,
        image=animal.image_filename
    )


@app.route('/api/habitats')
@login_required
def get_habitats():
    habitats = db.session.execute(
        select(Habitat).order_by(Habitat.habitat_name)
    ).scalars().all()

    return jsonify([
        {
            'id': habitat.habitat_id,
            'name': habitat.habitat_name
        }
        for habitat in habitats
    ])



@app.route('/api/animals')
@login_required
def get_animals():
    all_animals = db.session.execute(
        select(Animal).order_by(Animal.animal_id)
    ).scalars().all()

    return jsonify([
        {
            'animal_id': animal.animal_id,
            'name': animal.name,
            'species': animal.species,
            'habitat_id': animal.habitat_id,
            'habitat': (
                animal.habitat.habitat_name
                if animal.habitat else None
            ),
            'image_filename': animal.image_filename,
            'feeding_schedule_id': animal.feeding_schedule_id,
            'feeding_schedule': (
                animal.feeding_schedule.feeding_times
                if animal.feeding_schedule else ''
            ),
        }
        for animal in all_animals
    ])


@app.route('/api/feeding-schedules')
@login_required
def get_feeding_schedules():
    schedules = db.session.execute(
        select(FeedingSchedule)
    ).scalars().all()

    return jsonify([
        {
            'id': schedule.feeding_schedule_id,
            'name': schedule.feeding_times
        }
        for schedule in schedules
    ])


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
# Routes: shift swaps API
# --------------------------------------------------------------------------

SWAP_PENDING = 'pending'
SWAP_APPROVED = 'approved'
SWAP_DECLINED = 'declined'
SWAP_CANCELLED = 'cancelled'


def _json_error(message, status):
    """Return a JSON error response."""
    return jsonify(error=message), status


def _is_upcoming(shift):
    """True if the shift is dated today or later."""
    shift_day = parse_shift_date(shift.date)
    return shift_day is not None and shift_day >= date.today()


def _is_pending(swap):
    """True if the swap request is still waiting for an answer."""
    return (swap.request_status or '').lower() == SWAP_PENDING


def _display_name(employee):
    """Best human-readable name for an employee."""
    if employee is None:
        return 'Unknown'
    return employee.employee_name or employee.login_username


def _shift_dict(shift):
    """Serialize a shift for the swaps API (None if the shift is missing)."""
    if shift is None:
        return None
    shift_day = parse_shift_date(shift.date)
    start, end = shift_times(shift)
    return {
        'id': shift.shift_id,
        'date': shift_day.isoformat() if shift_day else None,
        'start': start,
        'end': end,
        'habitat': shift.habitat.habitat_name if shift.habitat else None,
    }


def _swap_dict(swap, shifts_by_id, employees):
    """Serialize a swap request with both shifts and both employees."""
    return {
        'id': swap.swap_id,
        'status': (swap.request_status or SWAP_PENDING).lower(),
        'requester': _display_name(employees.get(swap.requester_id)),
        'recipient': _display_name(employees.get(swap.recipient_id)),
        'offered': _shift_dict(shifts_by_id.get(swap.offered_shift_id)),
        'requested': _shift_dict(shifts_by_id.get(swap.requested_shift_id)),
    }


def _commit_or_error(action):
    """Commit the session; return a JSON error response on failure."""
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception('Could not %s swap', action)
        return _json_error('Could not save the change.', 500)
    return None


def _pending_swap_for(swap_id, role):
    """Load a pending swap the current user may act on.

    role is 'requester' (who sent it) or 'recipient' (who received it).
    Returns (swap, None) or (None, error_response).
    """
    swap = db.session.get(ShiftSwap, swap_id)
    if swap is None:
        return None, _json_error('Swap not found.', 404)
    owner_id = swap.requester_id if role == 'requester' else swap.recipient_id
    if owner_id != current_user.employee_id:
        return None, _json_error('You cannot change this request.', 403)
    if not _is_pending(swap):
        return None, _json_error('This request is no longer pending.', 409)
    return swap, None


@app.route('/api/swaps')
@login_required
def swaps_overview():
    """Everything the swaps page needs in one call.

    Returns the user's upcoming shifts, coworkers' upcoming shifts that could
    be requested, and the swap requests the user sent and received.
    """
    me = current_user.employee_id
    shifts = db.session.execute(select(EmployeeShift)).scalars().all()
    shifts_by_id = {s.shift_id: s for s in shifts}
    employees = {
        e.employee_id: e
        for e in db.session.execute(select(Employee)).scalars().all()
    }

    def sort_key(shift):
        return (parse_shift_date(shift.date) or date.max,
                shift.start_time or '')

    upcoming = sorted((s for s in shifts if _is_upcoming(s)), key=sort_key)

    my_shifts = [_shift_dict(s) for s in upcoming if s.employee_id == me]

    available = []
    for shift in upcoming:
        if shift.employee_id in (me, None):
            continue
        owner = employees.get(shift.employee_id)
        item = _shift_dict(shift)
        item['employee'] = _display_name(owner)
        item['role'] = owner.employee_type if owner else None
        available.append(item)

    swaps = db.session.execute(
        select(ShiftSwap)
        .where(or_(ShiftSwap.requester_id == me,
                   ShiftSwap.recipient_id == me))
        .order_by(ShiftSwap.swap_id.desc())
    ).scalars().all()

    return jsonify({
        'my_shifts': my_shifts,
        'available': available,
        'outgoing': [_swap_dict(s, shifts_by_id, employees)
                     for s in swaps if s.requester_id == me],
        'incoming': [_swap_dict(s, shifts_by_id, employees)
                     for s in swaps if s.recipient_id == me],
    })


@app.route('/api/swaps', methods=['POST'])
@login_required
def create_swap():
    """Request a swap: offer one of my shifts for a coworker's shift."""
    data = request.get_json(silent=True) or {}
    offered_id = data.get('offered_shift_id')
    requested_id = data.get('requested_shift_id')
    if not isinstance(offered_id, int) or not isinstance(requested_id, int):
        return _json_error('Choose both shifts.', 400)

    offered = db.session.get(EmployeeShift, offered_id)
    requested = db.session.get(EmployeeShift, requested_id)
    if offered is None or requested is None:
        return _json_error('Shift not found.', 404)

    me = current_user.employee_id
    if offered.employee_id != me:
        return _json_error('You can only offer your own shifts.', 403)
    if requested.employee_id in (me, None):
        return _json_error("Choose a coworker's shift.", 400)
    if not (_is_upcoming(offered) and _is_upcoming(requested)):
        return _json_error('Only upcoming shifts can be swapped.', 400)

    existing = db.session.execute(
        select(ShiftSwap).where(
            ShiftSwap.offered_shift_id == offered_id,
            ShiftSwap.requested_shift_id == requested_id)
    ).scalars().all()
    if any(_is_pending(s) for s in existing):
        return _json_error('You already requested this swap.', 409)

    swap = ShiftSwap(
        offered_shift_id=offered_id,
        requested_shift_id=requested_id,
        requester_id=me,
        recipient_id=requested.employee_id,
        request_status=SWAP_PENDING,
    )
    db.session.add(swap)
    error = _commit_or_error('create')
    if error:
        return error
    return jsonify(id=swap.swap_id), 201


@app.route('/api/swaps/<int:swap_id>/cancel', methods=['POST'])
@login_required
def cancel_swap(swap_id):
    """The requester withdraws a pending request."""
    swap, error = _pending_swap_for(swap_id, 'requester')
    if error:
        return error
    swap.request_status = SWAP_CANCELLED
    return _commit_or_error('cancel') or jsonify(status=SWAP_CANCELLED)


@app.route('/api/swaps/<int:swap_id>/decline', methods=['POST'])
@login_required
def decline_swap(swap_id):
    """The recipient turns down a pending request."""
    swap, error = _pending_swap_for(swap_id, 'recipient')
    if error:
        return error
    swap.request_status = SWAP_DECLINED
    return _commit_or_error('decline') or jsonify(status=SWAP_DECLINED)


@app.route('/api/swaps/<int:swap_id>/accept', methods=['POST'])
@login_required
def accept_swap(swap_id):
    """The recipient accepts: the two shifts change owners."""
    swap, error = _pending_swap_for(swap_id, 'recipient')
    if error:
        return error

    offered = db.session.get(EmployeeShift, swap.offered_shift_id)
    requested = db.session.get(EmployeeShift, swap.requested_shift_id)
    still_valid = (
        offered is not None and requested is not None
        and offered.employee_id == swap.requester_id
        and requested.employee_id == swap.recipient_id
        and _is_upcoming(offered) and _is_upcoming(requested))
    if not still_valid:
        swap.request_status = SWAP_CANCELLED
        return (_commit_or_error('expire')
                or _json_error('A shift changed, so this request expired.',
                               409))

    offered.employee_id = swap.recipient_id
    requested.employee_id = swap.requester_id
    swap.request_status = SWAP_APPROVED

    # Any other pending request that involves either shift is now stale.
    shift_ids = [offered.shift_id, requested.shift_id]
    others = db.session.execute(
        select(ShiftSwap).where(
            or_(ShiftSwap.offered_shift_id.in_(shift_ids),
                ShiftSwap.requested_shift_id.in_(shift_ids)),
            ShiftSwap.swap_id != swap.swap_id)
    ).scalars().all()
    for other in others:
        if _is_pending(other):
            other.request_status = SWAP_CANCELLED

    return _commit_or_error('accept') or jsonify(status=SWAP_APPROVED)


# --------------------------------------------------------------------------
# Entry point (local development only; the host runs `gunicorn app:app`)
# --------------------------------------------------------------------------

if __name__ == '__main__':
    # To create tables on a fresh database, run once:
    #     with app.app_context():
    #         db.create_all()
    app.run(debug=not IS_PRODUCTION, port=5001)