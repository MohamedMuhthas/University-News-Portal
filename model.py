from datetime import datetime
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Student(UserMixin, db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=True)
    password_hash = db.Column(db.String(255), nullable=True)
    full_name = db.Column(db.String(150))
    role = db.Column(db.String(20), default='student')
    roll_number = db.Column(db.String(50), unique=True)
    department = db.Column(db.String(100))
    semester = db.Column(db.Integer)
    phone = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Student {self.roll_number}>'

    def get_id(self):
        # Prefix id with role so flask-login can distinguish between
        # Student and Lecturer records with the same numeric id.
        return f"student-{self.id}"

    def is_admin(self):
        return self.role == 'admin'

    def can_create_post(self):
        return self.role in ['admin', 'lecturer']


class Lecturer(UserMixin, db.Model):
    __tablename__ = 'lecturers'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    password = db.Column(db.String(255), nullable=True)
    password_hash = db.Column(db.String(255), nullable=True)
    full_name = db.Column(db.String(150))
    role = db.Column(db.String(20), default='lecturer')
    employee_id = db.Column(db.String(50), unique=True)
    department = db.Column(db.String(100))
    specialization = db.Column(db.String(150))
    phone = db.Column(db.String(20))
    office_location = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    posts = db.relationship('Post', backref='author', lazy=True)
    gallery_images = db.relationship('GalleryImage', backref='uploader', lazy=True)

    def __repr__(self):
        return f'<Lecturer {self.employee_id}>'

    def is_admin(self):
        return self.role == 'admin'

    def can_create_post(self):
        return self.role in ['admin', 'lecturer']

    def get_id(self):
        # Prefix id with role so flask-login can distinguish between
        # Lecturer and Student records with the same numeric id.
        return f"lecturer-{self.id}"


class Post(db.Model):
    __tablename__ = 'posts'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)  # Education, Sports, Events
    cover_image = db.Column(db.String(255))  # filename
    date_posted = db.Column(db.DateTime, default=datetime.utcnow)
    author_id = db.Column(db.Integer, db.ForeignKey('lecturers.id'), nullable=False)
    views = db.Column(db.Integer, default=0)

    def __repr__(self):
        return f'<Post {self.title}>'


class GalleryImage(db.Model):
    __tablename__ = 'gallery_images'
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    caption = db.Column(db.String(255))
    event_name = db.Column(db.String(100))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('lecturers.id'), nullable=True)

    def __repr__(self):
        return f'<GalleryImage {self.filename}>'