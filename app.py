"""Mei Mei Conservatory: Flask app for employee login, shifts, and animals.

Configuration comes from environment variables (or a local .env file):
  DATABASE_URL  Postgres connection string (required)
  SECRET_KEY    Long random string for signing sessions (required)
  APP_ENV       Set to "production" on the host; leave unset locally
"""

import os
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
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
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix
from wtforms import (
    DateField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TimeField,
)
from wtforms.validators import (
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
    ValidationError,
)

from backend.alchemyBase import (
    Animal,
    EmployeeShift,
    AnimalNeed,
    Diet,
    FeedingSchedule,
    Habitat,
    ShiftSwap,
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
    # Largest request body Flask will accept (photos are capped below this).
    MAX_CONTENT_LENGTH=6 * 1024 * 1024,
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

# Employee types (lowercase) that may manage employees and shifts.
# Set MANAGER_ROLES (comma-separated, e.g. "ceo,zookeeper") to change it.
MANAGER_TYPES = {
    role.strip().lower()
    for role in os.environ.get('MANAGER_ROLES', 'ceo').split(',')
    if role.strip()
}
# Employee types (lowercase) that may edit animal records.
ANIMAL_EDITOR_TYPES = MANAGER_TYPES | {'zookeeper'}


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

    @property
    def is_manager(self):
        """True if this employee may manage employees and shifts."""
        return (self.employee_type or '').strip().lower() in MANAGER_TYPES

    @property
    def can_edit_animals(self):
        """True if this employee may edit animal records."""
        return (
            (self.employee_type or '').strip().lower() in ANIMAL_EDITOR_TYPES)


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
# Error pages
# --------------------------------------------------------------------------

@app.errorhandler(403)
def forbidden(error):
    """Explain why a page is off limits instead of a bare "Forbidden"."""
    if request.path.startswith('/api/'):
        return jsonify(error='You do not have permission to do that.'), 403
    return render_template(
        'forbidden.html', manager_roles=sorted(MANAGER_TYPES)), 403


@app.errorhandler(413)
def too_large(error):
    """Reject oversized uploads with a readable message."""
    return jsonify(error='That file is too large. Photos must be under 5 MB.'), 413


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
# Routes: shift swaps API
# --------------------------------------------------------------------------

SWAP_PENDING = 'pending'
SWAP_APPROVED = 'approved'
SWAP_REJECTED = 'rejected'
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
    swap.request_status = SWAP_REJECTED
    return _commit_or_error('decline') or jsonify(status=SWAP_REJECTED)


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
# Routes: animals API
# --------------------------------------------------------------------------

MAX_TEXT = 100


MAX_CARE_NOTES = 4000
MAX_DESC = 2000
DEFAULT_NEED_LABEL = 'Note'


def _sorted_needs(animal):
    """An animal's care needs in a stable order."""
    return sorted(animal.animal_needs, key=lambda n: n.need_id)


def _care_notes_text(animal):
    """Care needs as editable text: one "Need: instructions" per line."""
    lines = []
    for need in _sorted_needs(animal):
        desc = (need.need_desc or '').strip()
        instructions = (need.care_instructions or '').strip()
        if desc and instructions:
            lines.append(f'{desc}: {instructions}')
        elif desc or instructions:
            lines.append(desc or instructions)
    return '\n'.join(lines)


def _parse_care_notes(text):
    """Turn care-notes text into (need_desc, care_instructions) pairs.

    Each non-empty line is one need. "Feeding: raw fish" becomes
    ("Feeding", "raw fish"); a line without a colon becomes
    ("Note", the line).
    """
    needs = []
    for line in text.replace('\r\n', '\n').split('\n'):
        line = line.strip()
        if not line:
            continue
        if ':' in line:
            desc, instructions = (part.strip() for part in line.split(':', 1))
            if desc and instructions:
                needs.append((desc, instructions))
                continue
            line = line.strip(':').strip()
            if not line:
                continue
        needs.append((DEFAULT_NEED_LABEL, line))
    return needs


def _apply_care_notes(animal, text):
    """Make the animal's needs match the text, reusing existing rows.

    Does nothing if the text is exactly what is already shown, so untouched
    notes (including multi-line instructions) are never rewritten.
    """
    if text.replace('\r\n', '\n').strip() == _care_notes_text(animal):
        return
    wanted = _parse_care_notes(text)
    existing = _sorted_needs(animal)
    for index, (desc, instructions) in enumerate(wanted):
        if index < len(existing):
            existing[index].need_desc = desc
            existing[index].care_instructions = instructions
        else:
            animal.animal_needs.append(AnimalNeed(
                need_desc=desc, care_instructions=instructions))
    for extra in existing[len(wanted):]:
        db.session.delete(extra)


MAX_PHOTO_BYTES = 5 * 1024 * 1024
JPEG_MAGIC = b'\xff\xd8\xff'


def _photo_filename(animal):
    """The only filename this animal's photo may have: its name in lowercase
    with spaces removed, plus ".jpg" (Mei Mei -> "meimei.jpg").

    Returns None if the name has characters that are unsafe in a filename.
    """
    stem = ''.join((animal.name or '').lower().split())
    if not stem or not all(ch.isalnum() or ch in '-_' for ch in stem):
        return None
    return f'{stem}.jpg'


def _photo_url(filename):
    """URL for a photo, with a version so a replaced photo is not cached."""
    if not filename:
        return None
    version = {}
    try:
        path = os.path.join(app.static_folder, 'images', filename)
        version['v'] = int(os.path.getmtime(path))
    except OSError:
        pass
    return url_for('static', filename=f'images/{filename}', **version)


def _diet_label(diet):
    """Short text for a diet in a dropdown."""
    group = (diet.diet_group or '').strip()
    foods = (diet.food_items or '').strip()
    if group and foods:
        return f'{group}: {foods}'
    return group or foods or f'Diet {diet.diet_id}'


def _parse_dob(text):
    """Parse a birth date written as YYYY-MM-DD or MM/DD/YYYY, else None."""
    for fmt in ('%Y-%m-%d', '%m/%d/%Y'):
        try:
            return datetime.strptime(text.strip(), fmt).date()
        except (ValueError, AttributeError):
            continue
    return None


def _dob_iso(text):
    """A stored birth date as YYYY-MM-DD for a date input ('' if unknown)."""
    parsed = _parse_dob(text) if text else None
    return parsed.isoformat() if parsed else ''


def _animal_dict(animal):
    """Serialize an animal for the animals page."""
    needs = _care_notes_text(animal)
    photo = _photo_url(animal.image_filename)
    return {
        'id': animal.animal_id,
        'name': animal.name or '',
        'species': animal.species or '',
        'habitat_id': animal.habitat_id,
        'habitat': animal.habitat.habitat_name if animal.habitat else '',
        'feeding_schedule_id': animal.feeding_schedule_id,
        'feeding_schedule': (
            animal.feeding_schedule.feeding_times
            if animal.feeding_schedule else ''),
        'diet_id': animal.diet_id,
        'diet': _diet_label(animal.diet) if animal.diet else '',
        'animal_desc': animal.animal_desc or '',
        'date_of_birth': animal.date_of_birth or '',
        'date_of_birth_iso': _dob_iso(animal.date_of_birth),
        'weight': (float(animal.weight) if animal.weight is not None
                   else None),
        'care_notes': needs,
        'photo_url': photo,
        'photo_filename': _photo_filename(animal),
    }


def _animal_payload(data):
    """Validate an animal form. Returns (values, error_message)."""
    name = str(data.get('name', '')).strip()
    species = str(data.get('species', '')).strip()
    schedule_id = data.get('feeding_schedule_id')
    care_notes = data.get('care_notes')
    habitat_id = data.get('habitat_id')

    if not name or not species:
        return None, 'Name and species are required.'
    if len(name) > MAX_TEXT or len(species) > MAX_TEXT:
        return None, f'Keep name and species under {MAX_TEXT} characters.'
    if not isinstance(habitat_id, int) or db.session.get(
            Habitat, habitat_id) is None:
        return None, 'Choose a habitat.'
    if care_notes is not None:
        if not isinstance(care_notes, str):
            return None, 'Care notes must be text.'
        if len(care_notes) > MAX_CARE_NOTES:
            return None, f'Keep care notes under {MAX_CARE_NOTES} characters.'
    schedule, new_schedule = None, None
    if isinstance(data.get('new_feeding_schedule'), dict):
        times = str(data['new_feeding_schedule'].get(
            'feeding_times', '')).strip()
        if not times:
            return None, 'Enter the feeding times for the new schedule.'
        if len(times) > MAX_TEXT:
            return None, f'Keep feeding times under {MAX_TEXT} characters.'
        new_schedule = times
    elif schedule_id is not None:
        schedule = (db.session.get(FeedingSchedule, schedule_id)
                    if isinstance(schedule_id, int) else None)
        if schedule is None:
            return None, 'Choose a feeding schedule from the list.'

    diet, new_diet = None, None
    diet_id = data.get('diet_id')
    if isinstance(data.get('new_diet'), dict):
        group = str(data['new_diet'].get('diet_group', '')).strip()
        foods = str(data['new_diet'].get('food_items', '')).strip()
        if not group or not foods:
            return None, 'Enter a group and the food items for the new diet.'
        if len(group) > MAX_TEXT or len(foods) > MAX_CARE_NOTES:
            return None, 'The new diet is too long.'
        new_diet = (group, foods)
    elif diet_id is not None:
        diet = (db.session.get(Diet, diet_id)
                if isinstance(diet_id, int) else None)
        if diet is None:
            return None, 'Choose a diet from the list.'

    desc = data.get('animal_desc')
    if desc is not None and (not isinstance(desc, str)
                             or len(desc) > MAX_DESC):
        return None, f'Keep the description under {MAX_DESC} characters.'

    dob = None
    dob_text = str(data.get('date_of_birth') or '').strip()
    if dob_text:
        parsed = _parse_dob(dob_text)
        if parsed is None:
            return None, 'Enter the date of birth as a valid date.'
        if parsed > date.today():
            return None, 'The date of birth cannot be in the future.'
        dob = parsed.strftime('%m/%d/%Y')

    weight = None
    raw_weight = data.get('weight')
    if raw_weight not in (None, ''):
        try:
            weight = Decimal(str(raw_weight).strip())
        except InvalidOperation:
            return None, 'Weight must be a number.'
        if not weight.is_finite() or weight < 0 or weight > 100000:
            return None, 'Weight must be between 0 and 100000.'

    return {'name': name, 'species': species, 'schedule': schedule,
            'new_schedule': new_schedule, 'diet': diet, 'new_diet': new_diet,
            'animal_desc': (desc or '').strip() or None,
            'date_of_birth': dob, 'weight': weight,
            'habitat_id': habitat_id, 'care_notes': care_notes}, None


def _apply_animal_values(animal, values):
    """Copy validated form values onto an animal (creating new rows)."""
    animal.name = values['name']
    animal.species = values['species']
    animal.habitat_id = values['habitat_id']
    animal.animal_desc = values['animal_desc']
    animal.date_of_birth = values['date_of_birth']
    animal.weight = values['weight']
    if values['new_schedule']:
        animal.feeding_schedule = FeedingSchedule(
            feeding_times=values['new_schedule'])
    else:
        animal.feeding_schedule = values['schedule']
    if values['new_diet']:
        group, foods = values['new_diet']
        animal.diet = Diet(diet_group=group, food_items=foods)
    else:
        animal.diet = values['diet']


@app.route('/api/animals')
@login_required
def animals_overview():
    """All animals plus the habitat list, for the Our Animals page."""
    rows = db.session.execute(
        select(Animal).order_by(Animal.name)).scalars().all()
    habitats = db.session.execute(
        select(Habitat).order_by(Habitat.habitat_name)).scalars().all()
    schedules = db.session.execute(
        select(FeedingSchedule).order_by(FeedingSchedule.feeding_schedule_id)
    ).scalars().all()
    diets = db.session.execute(
        select(Diet).order_by(Diet.diet_id)).scalars().all()
    return jsonify({
        'diets': [{'id': d.diet_id, 'label': _diet_label(d)} for d in diets],
        'can_edit': current_user.can_edit_animals,
        'can_delete': current_user.is_manager,
        'feeding_schedules': [
            {'id': f.feeding_schedule_id,
             'label': f.feeding_times or f'Schedule {f.feeding_schedule_id}'}
            for f in schedules],
        'habitats': [{'id': h.habitat_id, 'name': h.habitat_name}
                     for h in habitats],
        'animals': [_animal_dict(a) for a in rows],
    })


@app.route('/api/animals', methods=['POST'])
@login_required
def create_animal():
    """Add an animal."""
    if not current_user.can_edit_animals:
        return _json_error('You do not have permission to add animals.', 403)
    values, problem = _animal_payload(request.get_json(silent=True) or {})
    if problem:
        return _json_error(problem, 400)

    animal = Animal()
    _apply_animal_values(animal, values)
    if values['care_notes']:
        _apply_care_notes(animal, values['care_notes'])
    db.session.add(animal)
    error = _commit_or_error('add animal')
    if error:
        return error
    return jsonify(_animal_dict(animal)), 201


@app.route('/api/animals/<int:animal_id>', methods=['PUT'])
@login_required
def update_animal(animal_id):
    """Update an animal's details, feeding schedule, and care notes."""
    if not current_user.can_edit_animals:
        return _json_error('You do not have permission to edit animals.', 403)
    animal = db.session.get(Animal, animal_id)
    if animal is None:
        return _json_error('Animal not found.', 404)
    values, problem = _animal_payload(request.get_json(silent=True) or {})
    if problem:
        return _json_error(problem, 400)

    _apply_animal_values(animal, values)
    if values['care_notes'] is not None:
        _apply_care_notes(animal, values['care_notes'])

    error = _commit_or_error('save animal')
    if error:
        return error
    return jsonify(_animal_dict(animal))


@app.route('/api/animals/<int:animal_id>/photo', methods=['POST'])
@login_required
def upload_animal_photo(animal_id):
    """Save an animal's photo.

    The upload must be named exactly like _photo_filename() (lowercase name
    plus .jpg) and must really be a JPEG. Anything else is rejected.
    """
    if not current_user.can_edit_animals:
        return _json_error('You do not have permission to add photos.', 403)
    animal = db.session.get(Animal, animal_id)
    if animal is None:
        return _json_error('Animal not found.', 404)

    expected = _photo_filename(animal)
    if expected is None:
        return _json_error(
            "This animal's name needs letters or numbers only (no "
            'punctuation) before a photo can be added.', 400)

    upload = request.files.get('photo')
    if upload is None or not upload.filename:
        return _json_error('Choose a photo file.', 400)
    if upload.filename != expected:
        return _json_error(
            f'The file must be named "{expected}": the animal\'s name in '
            'lowercase with no spaces, followed by .jpg.', 400)

    data = upload.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        return _json_error('Photos must be under 5 MB.', 400)
    if not data.startswith(JPEG_MAGIC):
        return _json_error('That file is not a JPEG image.', 400)

    folder = os.path.join(app.static_folder, 'images')
    target = os.path.join(folder, expected)
    try:
        os.makedirs(folder, exist_ok=True)
        with open(target + '.tmp', 'wb') as handle:
            handle.write(data)
        os.replace(target + '.tmp', target)
    except OSError:
        app.logger.exception('Could not save photo %s', expected)
        return _json_error('Could not save the photo on the server.', 500)

    animal.image_filename = expected
    error = _commit_or_error('save photo')
    if error:
        return error
    return jsonify(_animal_dict(animal))


@app.route('/api/animals/<int:animal_id>', methods=['DELETE'])
@login_required
def delete_animal(animal_id):
    """Delete an animal and its care needs (feeding schedules are kept).

    Managers only, because this cannot be undone.
    """
    if not current_user.is_manager:
        return _json_error('Only managers can delete animals.', 403)
    animal = db.session.get(Animal, animal_id)
    if animal is None:
        return _json_error('Animal not found.', 404)

    try:
        for need in list(animal.animal_needs):
            db.session.delete(need)
        db.session.delete(animal)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception('Could not delete animal %s', animal_id)
        return _json_error('Could not delete the animal.', 500)
    return jsonify(deleted=animal_id)


# --------------------------------------------------------------------------
# Admin: employees and shifts (managers only)
# --------------------------------------------------------------------------

PHONE_PATTERN = r'^[0-9+()\-.\s]{7,20}$'
EMAIL_PATTERN = r'^[^@\s]+@[^@\s]+\.[^@\s]+$'


def manager_required(view):
    """Allow only logged-in managers (see MANAGER_TYPES)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if not current_user.is_manager:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _strip(value):
    """WTForms filter: trim whitespace from text input."""
    return value.strip() if isinstance(value, str) else value


def _hash_password(plain):
    """Hash a password the same way the login check expects."""
    return bcrypt.generate_password_hash(plain).decode('utf-8')


def _try_commit(action):
    """Commit; on failure roll back, flash an error, and return False."""
    try:
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        app.logger.exception('Could not %s', action)
        flash(f'Could not {action}. Check the server log for details.',
              'error')
        return False
    return True


class EmployeeForm(FlaskForm):
    """Add or edit an employee. A blank password on edit keeps the old one."""

    employee_name = StringField(
        'Full name', filters=[_strip],
        validators=[InputRequired(), Length(max=100)])
    employee_type = StringField(
        'Role', filters=[_strip],
        validators=[InputRequired(), Length(max=60)])
    login_username = StringField(
        'Username', filters=[_strip],
        validators=[InputRequired(), Length(min=4, max=20)])
    password = PasswordField(
        'Password', validators=[Optional(), Length(min=8, max=20)])
    email = StringField(
        'Email', filters=[_strip],
        validators=[Optional(), Length(max=120),
                    Regexp(EMAIL_PATTERN, message='Enter a valid email.')])
    phone_number = StringField(
        'Phone', filters=[_strip],
        validators=[Optional(),
                    Regexp(PHONE_PATTERN, message='Enter a valid phone number.')])
    employee_availability = StringField(
        'Availability', filters=[_strip],
        validators=[Optional(), Length(max=100)])
    submit = SubmitField('Save employee')

    def __init__(self, *args, is_new=False, editing_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_new = is_new
        self.editing_id = editing_id

    def validate(self, extra_validators=None):
        """Also require a password when creating an employee."""
        valid = super().validate(extra_validators)
        if self.is_new and not self.password.data:
            self.password.errors = list(self.password.errors) + [
                'Enter a password for the new employee.']
            valid = False
        return valid

    def validate_login_username(self, field):
        """Usernames must be unique (compared ignoring case)."""
        query = select(Employee.employee_id).where(
            func.lower(Employee.login_username) == field.data.lower())
        if self.editing_id is not None:
            query = query.where(Employee.employee_id != self.editing_id)
        if db.session.execute(query).first():
            raise ValidationError('That username is already taken.')


class ShiftForm(FlaskForm):
    """Add a shift for one employee in one habitat."""

    employee_id = SelectField('Employee', coerce=int)
    habitat_id = SelectField('Habitat', coerce=int)
    date = DateField('Date', validators=[InputRequired()])
    start_time = TimeField('Start time', validators=[InputRequired()])
    duration = IntegerField(
        'Hours', validators=[InputRequired(), NumberRange(min=1, max=16)])
    submit = SubmitField('Add shift')

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.editing = editing

    def validate_date(self, field):
        """New shifts must be today or later (old shifts stay editable)."""
        if not self.editing and field.data < date.today():
            raise ValidationError('Choose today or a future date.')


def _find_conflict(employee_id, day, start, hours, ignore_id=None):
    """Return an existing shift of this employee that overlaps, else None."""
    new_start = datetime.combine(day, start)
    new_end = new_start + timedelta(hours=hours)
    existing = db.session.execute(
        select(EmployeeShift).where(
            EmployeeShift.employee_id == employee_id,
            EmployeeShift.date == day.strftime('%m/%d/%Y'))
    ).scalars().all()
    for row in existing:
        if ignore_id is not None and row.shift_id == ignore_id:
            continue
        try:
            row_start = datetime.combine(
                day, datetime.strptime(row.start_time, '%H:%M').time())
        except (ValueError, TypeError):
            continue
        row_end = row_start + timedelta(hours=float(row.duration or 0))
        if new_start < row_end and row_start < new_end:
            return row
    return None


def _role_suggestions():
    """Roles already in use, offered as suggestions on the employee form."""
    rows = db.session.execute(
        select(Employee.employee_type).distinct()
        .order_by(Employee.employee_type)
    ).scalars().all()
    return [role for role in rows if role]


def _employee_form_page(form, employee, is_new):
    """Render the shared add/edit employee page."""
    return render_template(
        'employee_form.html', form=form, employee=employee,
        is_new=is_new, roles=_role_suggestions(),
        manager_roles=sorted(MANAGER_TYPES))


@app.route('/employees')
@manager_required
def employee_list():
    """All employees, with links to add or edit."""
    rows = db.session.execute(
        select(Employee).order_by(Employee.employee_name)
    ).scalars().all()
    return render_template('employees.html', employees=rows)


@app.route('/employees/new', methods=['GET', 'POST'])
@manager_required
def employee_new():
    """Add an employee."""
    form = EmployeeForm(is_new=True)
    if form.validate_on_submit():
        db.session.add(Employee(
            login_username=form.login_username.data,
            login_password=_hash_password(form.password.data),
            employee_name=form.employee_name.data,
            phone_number=form.phone_number.data or None,
            email=form.email.data or None,
            employee_type=form.employee_type.data,
            employee_availability=form.employee_availability.data or None,
        ))
        if _try_commit('add the employee'):
            flash(f'Added {form.employee_name.data}.')
            return redirect(url_for('employee_list'))
    return _employee_form_page(form, None, True)


@app.route('/employees/<int:employee_id>/edit', methods=['GET', 'POST'])
@manager_required
def employee_edit(employee_id):
    """Edit an employee's details, role, or password."""
    employee = db.session.get(Employee, employee_id)
    if employee is None:
        abort(404)

    form = EmployeeForm(obj=employee, editing_id=employee_id)
    if form.validate_on_submit():
        dropping_own_role = (
            employee_id == current_user.employee_id
            and form.employee_type.data.lower() not in MANAGER_TYPES)
        if dropping_own_role:
            form.employee_type.errors.append(
                'You cannot remove your own manager role.')
        else:
            employee.login_username = form.login_username.data
            employee.employee_name = form.employee_name.data
            employee.employee_type = form.employee_type.data
            employee.phone_number = form.phone_number.data or None
            employee.email = form.email.data or None
            employee.employee_availability = (
                form.employee_availability.data or None)
            if form.password.data:
                employee.login_password = _hash_password(form.password.data)
            if _try_commit('update the employee'):
                flash(f'Saved changes to {employee.employee_name}.')
                return redirect(url_for('employee_list'))
    return _employee_form_page(form, employee, False)


RECENT_DAYS = 30


def _shift_choices(form):
    """Fill the employee and habitat dropdowns; return the name lookup."""
    people = db.session.execute(
        select(Employee).order_by(Employee.employee_name)
    ).scalars().all()
    habitats = db.session.execute(
        select(Habitat).order_by(Habitat.habitat_name)
    ).scalars().all()
    form.employee_id.choices = [
        (p.employee_id, _display_name(p)) for p in people]
    form.habitat_id.choices = [
        (hab.habitat_id, hab.habitat_name) for hab in habitats]
    return {p.employee_id: _display_name(p) for p in people}


def _shift_rows(names):
    """(upcoming, recent) shift lists for the manager page."""
    today = date.today()
    oldest = today - timedelta(days=RECENT_DAYS)
    upcoming, recent = [], []
    for shift in db.session.execute(select(EmployeeShift)).scalars().all():
        shift_day = parse_shift_date(shift.date)
        if shift_day is None or shift_day < oldest:
            continue
        start, end = shift_times(shift)
        item = {
            'id': shift.shift_id,
            'sort': (shift_day, shift.start_time or ''),
            'day': shift_day.strftime('%a, %b %d'),
            'time': f'{start} \u2013 {end}' if end else start,
            'employee': names.get(shift.employee_id, 'Unassigned'),
            'habitat': shift.habitat.habitat_name if shift.habitat else '\u2014',
            'present': bool(shift.present),
            'can_mark': shift_day <= today,
        }
        (recent if shift_day < today else upcoming).append(item)
    upcoming.sort(key=lambda item: item['sort'])
    recent.sort(key=lambda item: item['sort'], reverse=True)
    return upcoming, recent


def _shift_page(form, names, editing=None):
    """Render the manager shifts page (add form, or edit form)."""
    upcoming, recent = _shift_rows(names)
    return render_template(
        'shifts_manage.html', form=form, shifts=upcoming, recent=recent,
        editing=editing, recent_days=RECENT_DAYS)


@app.route('/shifts', methods=['GET', 'POST'])
@manager_required
def shift_manage():
    """Add shifts, and see everyone's upcoming and recent shifts."""
    form = ShiftForm()
    names = _shift_choices(form)
    if request.method == 'GET':
        form.date.data = date.today()
        form.start_time.data = time(7, 0)
        form.duration.data = 8

    if form.validate_on_submit():
        conflict = _find_conflict(
            form.employee_id.data, form.date.data,
            form.start_time.data, form.duration.data)
        if conflict:
            flash('That employee already has an overlapping shift that day.',
                  'error')
        else:
            db.session.add(EmployeeShift(
                employee_id=form.employee_id.data,
                habitat_id=form.habitat_id.data,
                date=form.date.data.strftime('%m/%d/%Y'),
                start_time=form.start_time.data.strftime('%H:%M'),
                duration=form.duration.data,
                present=False,
            ))
            if _try_commit('add the shift'):
                flash('Added the shift.')
                return redirect(url_for('shift_manage'))
    return _shift_page(form, names)


@app.route('/shifts/<int:shift_id>/edit', methods=['GET', 'POST'])
@manager_required
def shift_edit(shift_id):
    """Change a shift's employee, habitat, date, time, or length."""
    shift = db.session.get(EmployeeShift, shift_id)
    if shift is None:
        abort(404)
    form = ShiftForm(editing=True)
    names = _shift_choices(form)
    if request.method == 'GET':
        form.employee_id.data = shift.employee_id
        form.habitat_id.data = shift.habitat_id
        form.date.data = parse_shift_date(shift.date)
        try:
            form.start_time.data = datetime.strptime(
                shift.start_time, '%H:%M').time()
        except (ValueError, TypeError):
            form.start_time.data = time(7, 0)
        form.duration.data = shift.duration

    if form.validate_on_submit():
        conflict = _find_conflict(
            form.employee_id.data, form.date.data, form.start_time.data,
            form.duration.data, ignore_id=shift_id)
        if conflict:
            flash('That employee already has an overlapping shift that day.',
                  'error')
        else:
            shift.employee_id = form.employee_id.data
            shift.habitat_id = form.habitat_id.data
            shift.date = form.date.data.strftime('%m/%d/%Y')
            shift.start_time = form.start_time.data.strftime('%H:%M')
            shift.duration = form.duration.data
            if _try_commit('update the shift'):
                flash('Saved the shift.')
                return redirect(url_for('shift_manage'))
    return _shift_page(form, names, editing=shift)


@app.route('/shifts/<int:shift_id>/delete', methods=['POST'])
@manager_required
def shift_delete(shift_id):
    """Remove a shift, along with any swap requests that mention it."""
    shift = db.session.get(EmployeeShift, shift_id)
    if shift is None:
        abort(404)
    for swap in db.session.execute(select(ShiftSwap).where(or_(
            ShiftSwap.offered_shift_id == shift_id,
            ShiftSwap.requested_shift_id == shift_id))).scalars().all():
        db.session.delete(swap)
    db.session.delete(shift)
    if _try_commit('delete the shift'):
        flash('Deleted the shift.')
    return redirect(url_for('shift_manage'))


@app.route('/shifts/<int:shift_id>/present', methods=['POST'])
@manager_required
def shift_present(shift_id):
    """Record whether the employee attended a shift."""
    shift = db.session.get(EmployeeShift, shift_id)
    if shift is None:
        abort(404)
    shift.present = request.form.get('present') == '1'
    if _try_commit('record attendance'):
        flash('Marked present.' if shift.present else 'Marked absent.')
    return redirect(url_for('shift_manage'))


# --------------------------------------------------------------------------
# Entry point (local development only; the host runs `gunicorn app:app`)
# --------------------------------------------------------------------------

if __name__ == '__main__':
    # To create tables on a fresh database, run once:
    #     with app.app_context():
    #         db.create_all()
    app.run(debug=not IS_PRODUCTION, port=5001)
