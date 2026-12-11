# Based on YT tutorial: https://www.youtube.com/watch?v=71EU8gnZqZQ
# Based on GfG tutorial: https://www.geeksforgeeks.org/python/connect-flask-to-a-database-with-flask-sqlalchemy/ 
from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, login_user, LoginManager, login_required, logout_user, current_user
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField
from wtforms.validators import InputRequired, Length, ValidationError
from flask_bcrypt import Bcrypt
# from backend.alchemyBase import Base, Habitat, Diet, FeedingSchedule, Employee, EmployeeShift, ShiftSwap, Animal, AnimalNeed

with open("backend/pw.txt", "r") as f:
    password = f.read().strip()

app = Flask(__name__, template_folder = 'frontend', static_folder = 'frontend')
bcrypt = Bcrypt(app)
app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql://neondb_owner:{password}@ep-wandering-dust-bd5i971w.c-8.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require'
app.config['SECRET_KEY'] = 'secretkey'
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(Employee, int(user_id))

class Employee(db.Model, UserMixin):
    __tablename__ = "Employees"
    employee_id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, unique=True, nullable=False)
    password = db.Column(db.String, nullable=False)
    employee_name = db.Column(db.String)
    phone_number = db.Column(db.String)
    email = db.Column(db.String)
    employee_type = db.Column(db.String)
    employee_availability = db.Column(db.String)

    def get_id(self):
        return str(self.employee_id)

class RegisterForm(FlaskForm):
    username = StringField(validators=[
                           InputRequired(), Length(min=4, max=20)], render_kw={"placeholder": "Username"})

    password = PasswordField(validators=[
                             InputRequired(), Length(min=8, max=20)], render_kw={"placeholder": "Password"})

    submit = SubmitField('Register')

    def validate_username(self, username):
        existing_user_username = Employee.query.filter_by(
            username=username.data).first()
        if existing_user_username:
            raise ValidationError(
                'That id already exists. Please choose a different one.')


class LoginForm(FlaskForm):
    username = StringField(validators=[
                           InputRequired(), Length(min=4, max=20)], render_kw={"placeholder": "Username"})

    password = PasswordField(validators=[
                             InputRequired(), Length(min=8, max=20)], render_kw={"placeholder": "Password"})

    submit = SubmitField('Login')

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = Employee.query.filter_by(username=form.username.data).first()
        if user:
            if bcrypt.check_password_hash(user.password, form.password.data):
                login_user(user)
                return redirect(url_for('home'))
    return render_template('login.html', form=form)

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()

    if form.validate_on_submit():
        hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
        new_user = Employee(username=form.username.data, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/home', methods=['GET', 'POST'])
@login_required
def home():
    return render_template('home.html')

# Run the app and create database
if __name__ == '__main__':
    app.run(debug=True, port=5001)
    # with app.app_context():  # Needed for DB operations
    #     db.create_all()      # Creates the database and tables
    # app.run(debug=True)