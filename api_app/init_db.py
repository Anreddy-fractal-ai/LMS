import os

from dotenv import load_dotenv

from api_app.app import create_app
from api_app.app.extensions import db
from api_app.app.models import Employee


load_dotenv()
app = create_app()


with app.app_context():
    db.create_all()
    admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    if not admin_email or not admin_password:
        raise SystemExit("Set ADMIN_EMAIL and ADMIN_PASSWORD to create the evaluation admin.")
    admin = Employee.query.filter_by(email=admin_email).first()
    if admin is None:
        admin = Employee(full_name=os.getenv("ADMIN_NAME", "System Administrator"),
                         email=admin_email, role="Admin")
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.commit()
        print("Database tables created and administrator account added.")
    else:
        print("Database tables are ready; administrator account already exists.")

    employee_email = os.getenv("EMPLOYEE_EMAIL", "").strip().lower()
    employee_password = os.getenv("EMPLOYEE_PASSWORD", "")
    employee_name = os.getenv("EMPLOYEE_NAME", "Demo Employee")
    if employee_email or employee_password:
        if not employee_email or not employee_password:
            raise SystemExit("Set both EMPLOYEE_EMAIL and EMPLOYEE_PASSWORD for the demo employee.")
        employee = Employee.query.filter_by(email=employee_email).first()
        if employee is None:
            employee = Employee(full_name=employee_name, email=employee_email, role="Employee")
            employee.set_password(employee_password)
            db.session.add(employee)
            db.session.commit()
            print("Demo employee account added.")
        else:
            print("Demo employee account already exists.")