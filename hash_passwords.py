from app import app, db, bcrypt, Employee

with app.app_context():
    for emp in Employee.query.all():
        # bcrypt hashes start with "$2"; skip any already hashed
        if not emp.login_password.startswith("$2"):
            emp.login_password = bcrypt.generate_password_hash(
                emp.login_password
            ).decode("utf-8")
            print("Hashed:", emp.login_username)
    db.session.commit()
    print("Done")