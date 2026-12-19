# FILE WITH RESTRICTED ACCESS, ONLY FOR ADMINISTRATORS
# TO BE REMOVED THRU GITIGNORE (or not, since this is local and its an educational project xd)
import sys
sys.path.insert(0, "backend")

from config import app, db
from models import Contact

ADMIN_EMAIL = 'admin2@corp.pt'
ADMIN_PASSWORD = '123'

with app.app_context():
    db.create_all()
    existing = Contact.query.filter_by(email=ADMIN_EMAIL).first()
    if existing:
        print(f'Admin already exists! Email: {ADMIN_EMAIL}')
    else:
        admin = Contact(first_name='admin', last_name='admin', email=ADMIN_EMAIL, password=ADMIN_PASSWORD, role='Administrator', is_admin=1)
        db.session.add(admin)
        db.session.commit()
        print(f'Admin created! Email: {ADMIN_EMAIL} / Password: {ADMIN_PASSWORD}')
