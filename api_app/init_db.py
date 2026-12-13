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