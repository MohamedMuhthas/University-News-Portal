from app import app
from model import Student, Lecturer

with app.app_context():
    print('Students:', Student.query.count())
    for s in Student.query.limit(5):
        print('Student:', s.id, s.username, s.full_name, s.email, s.roll_number)
    print('Lecturers:', Lecturer.query.count())
    for l in Lecturer.query.limit(5):
        print('Lecturer:', l.id, l.username, l.full_name, l.email, l.employee_id)
