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
    clubs = db.relationship('Club', backref='creator', lazy=True, foreign_keys='Club.created_by')

    def __repr__(self):
        return f'<Lecturer {self.employee_id}>'

    def is_admin(self):
        return self.role == 'admin'

    def can_create_post(self):
        return self.role in ['admin', 'lecturer']

    def get_id(self):
        return f"lecturer-{self.id}"


class Post(db.Model):
    __tablename__ = 'posts'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), nullable=False)
    cover_image = db.Column(db.String(255))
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


class GalleryFolder(db.Model):
    __tablename__ = 'gallery_folders'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey('lecturers.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    images = db.relationship('GalleryFolderImage', backref='folder', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<GalleryFolder {self.name}>'


class GalleryFolderImage(db.Model):
    __tablename__ = 'gallery_folder_images'
    id = db.Column(db.Integer, primary_key=True)
    folder_id = db.Column(db.Integer, db.ForeignKey('gallery_folders.id'), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    caption = db.Column(db.String(255), nullable=True)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('lecturers.id'), nullable=True)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<GalleryFolderImage {self.filename}>'


class HeroBanner(db.Model):
    __tablename__ = 'hero_banners'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    subtitle = db.Column(db.String(300), nullable=False)
    image = db.Column(db.String(255), nullable=True)
    button_text = db.Column(db.String(80), default='Explore')
    button_link = db.Column(db.String(200), default='/events-day')
    active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey('lecturers.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<HeroBanner {self.title}>'


class Club(db.Model):
    __tablename__ = 'clubs'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False, unique=True)
    slug = db.Column(db.String(120), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=False)
    membership_details = db.Column(db.Text, nullable=True)
    leader_id = db.Column(db.Integer, nullable=False)
    leader_role = db.Column(db.String(20), default='student')
    created_by = db.Column(db.Integer, db.ForeignKey('lecturers.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    posts = db.relationship('ClubPost', backref='club', lazy=True, cascade='all, delete-orphan')

    def get_leader(self):
        if self.leader_role == 'student':
            return Student.query.get(self.leader_id)
        return Lecturer.query.get(self.leader_id)

    def can_manage(self, user):
        if user is None:
            return False
        if user.is_admin():
            return True
        if user.role == 'lecturer' and self.created_by == user.id:
            return True
        if user.role == 'club_leader' and self.leader_role == 'student' and self.leader_id == user.id:
            return True
        if user.role == self.leader_role and self.leader_id == user.id:
            return True
        return False

    def __repr__(self):
        return f'<Club {self.name}>'


class ClubPost(db.Model):
    __tablename__ = 'club_posts'
    id = db.Column(db.Integer, primary_key=True)
    club_id = db.Column(db.Integer, db.ForeignKey('clubs.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    post_type = db.Column(db.String(30), default='announcement')
    event_date = db.Column(db.DateTime, nullable=True)
    created_by = db.Column(db.Integer, nullable=False)
    created_by_role = db.Column(db.String(20), default='student')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def author(self):
        if self.created_by_role == 'student':
            return Student.query.get(self.created_by)
        return Lecturer.query.get(self.created_by)

    def __repr__(self):
        return f'<ClubPost {self.title}>'