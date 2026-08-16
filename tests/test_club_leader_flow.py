import os
os.environ['DATABASE_URL'] = 'sqlite:///:memory:'

import unittest

from app import app, db
from model import Student, Lecturer, GalleryImage


class ClubLeaderFlowTests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        self.app = app.test_client()
        with app.app_context():
            db.drop_all()
            db.create_all()
            student = Student(
                username='clublead',
                email='clublead@example.com',
                password='clubpass',
                password_hash='dummyhash',
                full_name='Club Leader',
                role='club_leader',
                department='Sports'
            )
            db.session.add(student)
            db.session.commit()

    def test_club_leader_can_log_in_and_redirect_to_manage_clubs(self):
        response = self.app.post('/login', data={
            'role': 'club_leader',
            'username': 'clublead',
            'password': 'clubpass'
        }, follow_redirects=False)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers['Location'], '/club/manage')

    def test_lecturer_can_access_featured_hero_upload_page(self):
        with app.app_context():
            lecturer = Lecturer(
                username='lecturer1',
                email='lecturer1@example.com',
                password='lectpass',
                password_hash='dummyhash',
                full_name='Lecturer One',
                role='lecturer',
                employee_id='EMP001'
            )
            db.session.add(lecturer)
            db.session.commit()

        with app.test_client() as client:
            login_response = client.post('/login', data={
                'role': 'lecturer',
                'username': 'lecturer1',
                'password': 'lectpass'
            }, follow_redirects=False)

            self.assertEqual(login_response.status_code, 302)

            page = client.get('/featured-hero')
            self.assertEqual(page.status_code, 200)
            self.assertIn('Upload Featured Hero Image', page.get_data(as_text=True))

    def test_student_cannot_see_delete_button_in_gallery(self):
        with app.app_context():
            lecturer = Lecturer(
                username='lecturer2',
                email='lecturer2@example.com',
                password='lectpass2',
                password_hash='dummyhash',
                full_name='Lecturer Two',
                role='lecturer',
                employee_id='EMP002'
            )
            student = Student(
                username='student1',
                email='student1@example.com',
                password='studpass',
                password_hash='dummyhash',
                full_name='Student One',
                role='student',
                department='CS'
            )
            db.session.add_all([lecturer, student])
            db.session.commit()

            image = GalleryImage(
                filename='sample.jpg',
                caption='Campus event',
                event_name='Spring Fair',
                uploaded_by=lecturer.id
            )
            db.session.add(image)
            db.session.commit()

        with app.test_client() as client:
            client.post('/login', data={
                'role': 'student',
                'username': 'student1',
                'password': 'studpass'
            }, follow_redirects=False)

            page = client.get('/gallery')
            self.assertEqual(page.status_code, 200)
            self.assertIn('Download', page.get_data(as_text=True))
            self.assertNotIn('Delete Photo', page.get_data(as_text=True))


if __name__ == '__main__':
    unittest.main()
