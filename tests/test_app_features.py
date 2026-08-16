import pathlib
import unittest

from app import app
from model import Club, ClubPost, HeroBanner, Student


class ClubAndProjectFeatureTests(unittest.TestCase):
    def test_club_models_exist(self):
        self.assertIsNotNone(Club)
        self.assertIsNotNone(ClubPost)
        self.assertIsNotNone(HeroBanner)

    def test_app_does_not_reset_database_on_startup(self):
        source = pathlib.Path('app.py').read_text(encoding='utf-8')
        self.assertNotIn('drop_all()', source)

    def test_student_model_is_available_for_persistence(self):
        self.assertIsNotNone(Student)


if __name__ == '__main__':
    unittest.main()
