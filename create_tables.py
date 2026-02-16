from app import app
from model import db, Lecturer, Student
from werkzeug.security import generate_password_hash

with app.app_context():
    # Create missing tables without dropping existing data
    db.create_all()

    # Ensure default lecturer with id=1 exists
    lecturer = Lecturer.query.get(1)
    if not lecturer:
        lecturer = Lecturer(
            id=1,
            username='Lec01',
            email='lecturer01@university.edu',
            password='lec@01',
            password_hash=generate_password_hash('lec@01'),
            full_name='Default Lecturer',
            role='lecturer',
            employee_id='LEC01',
            department='Technology',
            specialization='General',
            phone='0774545850',
            office_location='Main Campus'
        )
        db.session.add(lecturer)
        db.session.commit()
        print('Default lecturer created (id=1)')
    else:
        print('Default lecturer already exists:', lecturer.username)

    # Report counts
    print('Students:', Student.query.count())
    print('Lecturers:', Lecturer.query.count())
