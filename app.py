import os
import pymysql
pymysql.install_as_MySQLdb()
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, abort
from markupsafe import Markup
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from config import Config
from model import db, Post, GalleryImage, GalleryFolder, GalleryFolderImage, Student, Lecturer, Club, ClubPost, HeroBanner
from datetime import datetime

app = Flask(__name__)
app.config.from_object(Config)

# Initialize database
db.init_app(app)

# Initialize login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

ALLOWED_EXTENSIONS = app.config['ALLOWED_EXTENSIONS']

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def render_linked_text(text):
    """Convert plain URLs in text to clickable links."""
    if not text:
        return ''
    import re
    pattern = r'https?://\S+|www\.\S+'
    replaced = re.sub(pattern, lambda m: f'<a href="{m.group(0)}" target="_blank" rel="noopener noreferrer">{m.group(0)}</a>', text)
    return replaced.replace('\n', '<br>')

app.jinja_env.globals['render_linked_text'] = render_linked_text

@login_manager.user_loader
def load_user(user_id):
    # user_id is prefixed with role (e.g. "lecturer-1" or "student-5")
    try:
        role, uid = user_id.split('-', 1)
        uid = int(uid)
    except Exception:
        return None

    if role == 'lecturer':
        return Lecturer.query.get(uid)
    if role == 'student':
        return Student.query.get(uid)
    return None

# ==================== PUBLIC ROUTES ====================

@app.route('/')
def home():
    """Home page showing latest posts and gallery preview"""
    page = request.args.get('page', 1, type=int)
    posts = Post.query.order_by(Post.date_posted.desc()).paginate(page=page, per_page=9)
    gallery_preview = GalleryImage.query.order_by(GalleryImage.uploaded_at.desc()).limit(4).all()
    hero_banner = HeroBanner.query.filter_by(active=True).first()
    return render_template('home.html', posts=posts, gallery_preview=gallery_preview, hero_banner=hero_banner)

@app.route('/category/<string:cat>')
@login_required
def category(cat):
    """Display posts by category"""
    page = request.args.get('page', 1, type=int)
    cat_title = cat.capitalize()
    posts = Post.query.filter_by(category=cat_title).order_by(Post.date_posted.desc()).paginate(page=page, per_page=9)
    return render_template('category.html', posts=posts, category=cat_title)

@app.route('/post/<int:post_id>')
@login_required
def post_detail(post_id):
    """Single post detail page"""
    post = Post.query.get_or_404(post_id)
    # Increment view count
    post.views += 1
    db.session.commit()
    # Get related posts from same category
    related = Post.query.filter(
        Post.category == post.category, 
        Post.id != post.id
    ).order_by(Post.date_posted.desc()).limit(3).all()
    return render_template('post_detail.html', post=post, related=related)

@app.route('/gallery')
@login_required
def gallery():
    """Memory Booth gallery page"""
    folders = GalleryFolder.query.order_by(GalleryFolder.created_at.desc()).all()
    page = request.args.get('page', 1, type=int)
    images = GalleryImage.query.order_by(GalleryImage.uploaded_at.desc()).paginate(page=page, per_page=12)
    return render_template('gallery.html', images=images, folders=folders)

@app.route('/gallery/folder/<int:folder_id>')
@login_required
def gallery_folder(folder_id):
    """View a gallery folder with multiple event photos."""
    folder = GalleryFolder.query.get_or_404(folder_id)
    images = GalleryFolderImage.query.filter_by(folder_id=folder.id).order_by(GalleryFolderImage.uploaded_at.desc()).all()
    return render_template('gallery_folder.html', folder=folder, images=images)

@app.route('/gallery/folder/create', methods=['GET', 'POST'])
@login_required
def create_gallery_folder():
    """Lecturers, admins, and club leaders can create event folders."""
    if current_user.role not in ['lecturer', 'admin', 'club_leader']:
        abort(403)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()

        if not name:
            flash('Folder name is required.', 'danger')
            return redirect(url_for('create_gallery_folder'))

        folder = GalleryFolder(name=name, description=description, created_by=current_user.id)
        db.session.add(folder)
        db.session.commit()
        flash('Gallery folder created successfully.', 'success')
        return redirect(url_for('gallery'))

    return render_template('gallery_folder_create.html')

@app.route('/gallery/folder/<int:folder_id>/upload', methods=['POST'])
@login_required
def upload_gallery_folder_images(folder_id):
    """Upload photos into a folder."""
    if current_user.role not in ['lecturer', 'admin', 'club_leader']:
        abort(403)

    folder = GalleryFolder.query.get_or_404(folder_id)
    files = request.files.getlist('images')
    caption = request.form.get('caption', '').strip()

    if not files:
        flash('Please choose at least one image.', 'danger')
        return redirect(url_for('gallery_folder', folder_id=folder.id))

    for file in files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            saved_name = f"{timestamp}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], saved_name))
            img = GalleryFolderImage(
                folder_id=folder.id,
                filename=saved_name,
                caption=caption,
                uploaded_by=current_user.id
            )
            db.session.add(img)

    db.session.commit()
    flash('Images uploaded to the folder successfully.', 'success')
    return redirect(url_for('gallery_folder', folder_id=folder.id))

@app.route('/download-image/<int:image_id>')
@login_required
def download_image(image_id):
    """Download gallery image for students"""
    if current_user.role not in ['student', 'club_leader', 'lecturer', 'admin']:
        abort(403)
    
    image = GalleryImage.query.get_or_404(image_id)
    return send_from_directory(
        app.config['UPLOAD_FOLDER'],
        image.filename,
        as_attachment=True
    )

@app.route('/gallery/image/<int:image_id>/delete', methods=['POST'])
@login_required
def delete_gallery_image(image_id):
    """Lecturers/admins can delete uploaded gallery images."""
    if current_user.role not in ['lecturer', 'admin']:
        abort(403)

    image = GalleryImage.query.get_or_404(image_id)
    if image.filename:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], image.filename)
        if os.path.exists(image_path):
            os.remove(image_path)

    db.session.delete(image)
    db.session.commit()
    flash('Photo deleted successfully.', 'success')
    return redirect(url_for('gallery'))

@app.route('/gallery/folder/<int:folder_id>/image/<int:image_id>/delete', methods=['POST'])
@login_required
def delete_gallery_folder_image(folder_id, image_id):
    """Lecturers/admins can delete images from a memory folder."""
    if current_user.role not in ['lecturer', 'admin']:
        abort(403)

    folder = GalleryFolder.query.get_or_404(folder_id)
    image = GalleryFolderImage.query.filter_by(id=image_id, folder_id=folder.id).first_or_404()
    if image.filename:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], image.filename)
        if os.path.exists(image_path):
            os.remove(image_path)

    db.session.delete(image)
    db.session.commit()
    flash('Folder photo deleted successfully.', 'success')
    return redirect(url_for('gallery_folder', folder_id=folder.id))

@app.route('/featured-hero', methods=['GET', 'POST'])
@login_required
def featured_hero():
    """Dedicated page for the homepage hero image. Lecturers/admins can upload a featured photo while students only view it."""
    banner = HeroBanner.query.filter_by(active=True).first()

    if request.method == 'POST':
        if current_user.role not in ['lecturer', 'admin']:
            abort(403)

        file = request.files.get('image')
        if not file or not allowed_file(file.filename):
            flash('Please upload a valid image file.', 'danger')
            return redirect(url_for('featured_hero'))

        filename = secure_filename(file.filename)
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        filename_saved = f"{timestamp}_{filename}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename_saved))

        if banner and banner.image:
            old_path = os.path.join(app.config['UPLOAD_FOLDER'], banner.image)
            if os.path.exists(old_path):
                os.remove(old_path)
            banner.image = filename_saved
        else:
            banner = HeroBanner(
                title='Campus Spotlight',
                subtitle='University highlights and exciting moments from campus life.',
                image=filename_saved,
                button_text='Explore',
                button_link='/events-day',
                created_by=current_user.id
            )
            db.session.add(banner)

        db.session.commit()
        flash('Featured hero image updated successfully.', 'success')
        return redirect(url_for('featured_hero'))

    return render_template('featured_hero.html', banner=banner)

@app.route('/search')
@login_required
def search():
    """Search main topics and matching content from news posts."""
    page = request.args.get('page', 1, type=int)
    q = request.args.get('q', '').strip()
    if q:
        posts = Post.query.filter(
            (Post.title.ilike(f'%{q}%')) |
            (Post.category.ilike(f'%{q}%')) |
            (Post.content.ilike(f'%{q}%'))
        ).order_by(Post.date_posted.desc()).paginate(page=page, per_page=9)
    else:
        posts = Post.query.paginate(page=page, per_page=9)
    return render_template('category.html', posts=posts, category=f"Search results for '{q}'")

@app.route('/events-day')
def events_day():
    """Display a day-based list of all upcoming events."""
    today = datetime.utcnow().date()
    event_posts = ClubPost.query.filter(ClubPost.event_date.isnot(None)).order_by(ClubPost.event_date.asc()).all()
    return render_template('events_day.html', event_posts=event_posts, today=today)

@app.route('/clubs')
def clubs_page():
    """Show all clubs with details and leader info."""
    clubs = Club.query.order_by(Club.name.asc()).all()
    return render_template('clubs.html', clubs=clubs)

@app.route('/club/<string:slug>')
def club_detail(slug):
    """Public view for each club."""
    club = Club.query.filter_by(slug=slug).first_or_404()
    posts = ClubPost.query.filter_by(club_id=club.id).order_by(ClubPost.created_at.desc()).all()
    return render_template('club_detail.html', club=club, posts=posts)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Serve uploaded files"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ==================== AUTH ROUTES ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login"""
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        selected_role = request.form.get('role')
        
        if not selected_role:
            flash('Please select your user type', 'danger')
            return render_template('login.html')
        
        user = None
        if selected_role == 'lecturer':
            user = Lecturer.query.filter_by(username=username).first()
        elif selected_role in ['student', 'club_leader']:
            user = Student.query.filter_by(username=username, role=selected_role).first()

        if user and ( (hasattr(user, 'password') and user.password == password) or (hasattr(user, 'password_hash') and user.password_hash and check_password_hash(user.password_hash, password)) ):
            if user.role != selected_role:
                flash('Invalid user type for this account', 'danger')
                return render_template('login.html')

            login_user(user)
            flash('Logged in successfully!', 'success')

            if user.role == 'lecturer':
                return redirect(url_for('manage_students'))
            if user.role == 'club_leader':
                return redirect(url_for('manage_clubs'))
            return redirect(url_for('home'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    """User logout"""
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

@app.route('/lecturer/manage-students', methods=['GET', 'POST'])
@login_required
def manage_students():
    """Lecturer page to create student or club leader accounts."""
    if current_user.role != 'lecturer':
        abort(403)
    
    if request.method == 'POST':
        account_type = request.form.get('account_type', 'student')
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        department = request.form.get('department', '').strip()
        phone = request.form.get('phone', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        semester = request.form.get('semester', '')

        if account_type == 'club_leader':
            required = [full_name, email, username, password, department]
            if not all(required):
                flash('Please fill all required club leader fields!', 'danger')
                return redirect(url_for('manage_students'))
        else:
            required = [full_name, email, username, password, roll_number, department]
            if not all(required):
                flash('Please fill all required student fields!', 'danger')
                return redirect(url_for('manage_students'))

        existing = Student.query.filter((Student.username == username) | (Student.email == email)).first()
        if account_type == 'student' and roll_number:
            existing = existing or Student.query.filter_by(roll_number=roll_number).first()
        if existing or Lecturer.query.filter((Lecturer.username == username) | (Lecturer.email == email)).first():
            flash('Username, email or roll number already exists!', 'danger')
            return redirect(url_for('manage_students'))

        hashed = generate_password_hash(password)
        role = account_type if account_type == 'club_leader' else 'student'
        new_account = Student(
            username=username,
            email=email,
            password=password,
            password_hash=hashed,
            full_name=full_name,
            role=role,
            roll_number=roll_number if account_type == 'student' else None,
            department=department,
            semester=int(semester) if account_type == 'student' and semester else None,
            phone=phone
        )
        db.session.add(new_account)
        db.session.commit()

        label = 'Club leader' if account_type == 'club_leader' else 'Student'
        flash(f'{label} account created successfully! Username: {username}, Password: {password}', 'success')
        print(f"[Enrollment Email] To: {email} | Subject: Portal Enrollment Successful | Message: Welcome {full_name}, your userID is {username} and password is {password}.")
        return redirect(url_for('manage_students'))
    
    students = Student.query.order_by(Student.full_name.asc()).all()
    return render_template('manage_students.html', students=students)


@app.route('/lecturer/edit-student/<int:student_id>', methods=['GET', 'POST'])
@login_required
def edit_student(student_id):
    """Edit student details (lecturer only)"""
    if current_user.role != 'lecturer' and not current_user.is_admin():
        abort(403)

    student = Student.query.get_or_404(student_id)

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        department = request.form.get('department', '').strip()
        semester = request.form.get('semester', '')
        phone = request.form.get('phone', '').strip()

        if not all([full_name, email, username, roll_number, department]):
            flash('Please fill all required fields!', 'danger')
            return redirect(url_for('edit_student', student_id=student.id))

        # Ensure uniqueness excluding current student
        exists = Student.query.filter(
            ((Student.username == username) | (Student.email == email) | (Student.roll_number == roll_number)) & (Student.id != student.id)
        ).first()
        if exists or Lecturer.query.filter((Lecturer.username == username) | (Lecturer.email == email)).first():
            flash('Username, email or roll number already exists!', 'danger')
            return redirect(url_for('edit_student', student_id=student.id))

        student.full_name = full_name
        student.email = email
        student.username = username
        student.roll_number = roll_number
        student.department = department
        student.semester = int(semester) if semester else None
        student.phone = phone

        db.session.commit()
        flash('Student updated successfully.', 'success')
        return redirect(url_for('manage_students'))

    return render_template('edit_student.html', student=student)

@app.route('/admin/signup', methods=['GET', 'POST'])
def admin_signup():
    """Admin signup (requires admin code)"""
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        admin_code = request.form.get('admin_code', '')
        
        if password != confirm:
            flash('Passwords do not match!', 'danger')
            return redirect(url_for('admin_signup'))
        
        if admin_code != app.config['ADMIN_SIGNUP_CODE']:
            flash('Invalid admin access code!', 'danger')
            return redirect(url_for('admin_signup'))
        if Student.query.filter((Student.username == username) | (Student.email == email)).first() or Lecturer.query.filter((Lecturer.username == username) | (Lecturer.email == email)).first():
            flash('Username or email already exists!', 'danger')
            return redirect(url_for('admin_signup'))

        # Create an admin as a Lecturer record (role='admin')
        hashed = generate_password_hash(password)
        new_lect = Lecturer(
            username=username,
            email=email,
            password=password,
            password_hash=hashed,
            full_name=full_name,
            role='admin',
            employee_id=f'ADM{int(datetime.utcnow().timestamp())}'
        )
        db.session.add(new_lect)
        db.session.commit()

        flash('Admin account created successfully! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('admin_signup.html')

# ==================== ADMIN MANAGEMENT ROUTES ====================

@app.route('/admin/users', methods=['GET', 'POST'])
@login_required
def manage_users():
    """Admin user management - create/edit/delete users"""
    if not current_user.is_admin():
        flash('Only admins can manage users!', 'danger')
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'create':
            full_name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip()
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            role = request.form.get('role', 'student')

            if not all([full_name, email, username, password]):
                flash('All fields are required!', 'danger')
                return redirect(url_for('manage_users'))

            if Student.query.filter((Student.username == username) | (Student.email == email)).first() or Lecturer.query.filter((Lecturer.username == username) | (Lecturer.email == email)).first():
                flash('Username or email already exists!', 'danger')
                return redirect(url_for('manage_users'))

            hashed = generate_password_hash(password)
            if role == 'lecturer' or role == 'admin':
                new_lect = Lecturer(
                    username=username,
                    email=email,
                    password=password,
                    password_hash=hashed,
                    full_name=full_name,
                    role=role,
                    employee_id=f'LEC{int(datetime.utcnow().timestamp())}'
                )
                db.session.add(new_lect)
            else:
                new_student = Student(
                    username=username,
                    email=email,
                    password=password,
                    password_hash=hashed,
                    full_name=full_name,
                    role='student'
                )
                db.session.add(new_student)

            db.session.commit()
            flash(f'User {username} created successfully!', 'success')
            return redirect(url_for('manage_users'))

        elif action == 'delete':
            user_id = request.form.get('user_id')
            # Try lecturer first
            user = Lecturer.query.get(user_id)
            if not user:
                user = Student.query.get(user_id)
            if not user:
                flash('User not found', 'danger')
                return redirect(url_for('manage_users'))
            if str(user.id) == str(current_user.id):
                flash('You cannot delete your own account!', 'danger')
                return redirect(url_for('manage_users'))
            db.session.delete(user)
            db.session.commit()
            flash(f'User deleted successfully!', 'success')
            return redirect(url_for('manage_users'))
    
    # Build unified user list for templates to avoid attribute differences
    users = []
    for lect in Lecturer.query.all():
        users.append({
            'id': lect.id,
            'full_name': lect.full_name,
            'username': lect.username,
            'email': lect.email,
            'role': lect.role,
            'posts_count': len(getattr(lect, 'posts', []))
        })
    for stud in Student.query.all():
        users.append({
            'id': stud.id,
            'full_name': stud.full_name,
            'username': stud.username,
            'email': stud.email,
            'role': stud.role,
            'posts_count': 0
        })

    return render_template('admin_users.html', users=users)

# ==================== CONTENT CREATION ROUTES ====================

@app.route('/create-post', methods=['GET', 'POST'])
@login_required
def create_post():
    """Create new post (for lecturers and admins)"""
    if not current_user.can_create_post():
        flash('Only lecturers and admins can create posts!', 'danger')
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        category = request.form.get('category', 'Events')
        file = request.files.get('cover_image')
        
        filename_saved = None
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            filename_saved = f"{timestamp}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename_saved))
        
        # Create post
        post = Post(
            title=title,
            content=content,
            category=category,
            cover_image=filename_saved,
            author_id=current_user.id
        )
        db.session.add(post)
        db.session.commit()
        
        flash('Post published successfully!', 'success')
        return redirect(url_for('post_detail', post_id=post.id))
    
    return render_template('admin_create.html')

@app.route('/delete-post/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    """Delete a post (only by author who is a lecturer)"""
    post = Post.query.get_or_404(post_id)
    
    # Only allow the author (lecturer) or an admin to delete
    if not (current_user.is_admin() or (current_user.role == 'lecturer' and post.author_id == current_user.id)):
        flash('You are not allowed to delete this post!', 'danger')
        return redirect(url_for('post_detail', post_id=post_id))
    
    # Delete the post's cover image if exists
    if post.cover_image:
        image_path = os.path.join(app.config['UPLOAD_FOLDER'], post.cover_image)
        if os.path.exists(image_path):
            os.remove(image_path)
    
    post_title = post.title
    db.session.delete(post)
    db.session.commit()
    
    flash(f'Post "{post_title}" deleted successfully!', 'success')
    return redirect(url_for('home'))

@app.route('/edit-post/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    """Edit a post (only by author who is a lecturer)"""
    post = Post.query.get_or_404(post_id)
    
    # Only allow the author (lecturer) or an admin to edit
    if not (current_user.is_admin() or (current_user.role == 'lecturer' and post.author_id == current_user.id)):
        flash('You are not allowed to edit this post!', 'danger')
        return redirect(url_for('post_detail', post_id=post_id))
    
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        content = request.form.get('content', '').strip()
        category = request.form.get('category', 'Events')
        file = request.files.get('cover_image')
        
        # Update post
        post.title = title
        post.content = content
        post.category = category
        
        # Handle new cover image
        if file and allowed_file(file.filename):
            # Delete old image if exists
            if post.cover_image:
                old_path = os.path.join(app.config['UPLOAD_FOLDER'], post.cover_image)
                if os.path.exists(old_path):
                    os.remove(old_path)
            
            # Save new image
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            filename_saved = f"{timestamp}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename_saved))
            post.cover_image = filename_saved
        
        db.session.commit()
        flash('Post updated successfully!', 'success')
        return redirect(url_for('post_detail', post_id=post.id))
    
    return render_template('edit_post.html', post=post)

@app.route('/upload-gallery', methods=['POST'])
@login_required
def upload_gallery():
    """Upload image to Memory Booth gallery"""
    if current_user.role not in ['lecturer', 'admin']:
        abort(403)
    file = request.files.get('image')
    caption = request.form.get('caption', '').strip()
    event_name = request.form.get('event_name', '').strip()
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
        filename_saved = f"{timestamp}_{filename}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename_saved))
        
        img = GalleryImage(
            filename=filename_saved,
            caption=caption,
            event_name=event_name,
            uploaded_by=current_user.id
        )
        db.session.add(img)
        db.session.commit()
        
        flash('Photo uploaded to Memory Booth!', 'success')
    else:
        flash('Please upload a valid image file.', 'danger')
    
    return redirect(url_for('gallery'))

@app.route('/club/manage', methods=['GET', 'POST'])
@login_required
def manage_clubs():
    """Lecturer, admin, or club leader can create and manage a club."""
    if current_user.role not in ['lecturer', 'admin', 'club_leader']:
        abort(403)

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create_club':
            name = request.form.get('name', '').strip()
            description = request.form.get('description', '').strip()
            membership_details = request.form.get('membership_details', '').strip()
            leader_id = request.form.get('leader_id', '').strip()
            leader_role = request.form.get('leader_role', 'student')

            if not name or not description:
                flash('Club name and description are required.', 'danger')
                return redirect(url_for('manage_clubs'))

            if Club.query.filter_by(name=name).first():
                flash('A club with this name already exists.', 'danger')
                return redirect(url_for('manage_clubs'))

            if current_user.role == 'club_leader':
                leader = Student.query.filter_by(id=current_user.id, role='club_leader').first()
                leader_role = 'student'
            elif leader_role == 'student':
                leader = Student.query.get(int(leader_id)) if leader_id else None
            else:
                leader = Lecturer.query.get(int(leader_id)) if leader_id else None

            if not leader:
                flash('Please select a valid club leader.', 'danger')
                return redirect(url_for('manage_clubs'))

            slug = name.lower().replace(' ', '-')
            club = Club(
                name=name,
                slug=slug,
                description=description,
                membership_details=membership_details,
                leader_id=leader.id,
                leader_role=leader_role,
                created_by=current_user.id
            )
            db.session.add(club)
            db.session.commit()
            flash('Club created successfully.', 'success')
            return redirect(url_for('manage_clubs'))

        elif action == 'create_leader':
            leader_name = request.form.get('leader_name', '').strip()
            leader_email = request.form.get('leader_email', '').strip()
            leader_username = request.form.get('leader_username', '').strip()
            leader_password = request.form.get('leader_password', '')
            leader_role = request.form.get('leader_role', 'student')
            club_id = request.form.get('club_id', type=int)

            if not leader_name or not leader_email or not leader_username or not leader_password or not club_id:
                flash('Please fill all club leader fields.', 'danger')
                return redirect(url_for('manage_clubs'))

            if leader_role == 'student':
                existing = Student.query.filter((Student.username == leader_username) | (Student.email == leader_email)).first()
                if existing:
                    flash('Student leader account already exists.', 'danger')
                    return redirect(url_for('manage_clubs'))
                leader = Student(
                    username=leader_username,
                    email=leader_email,
                    password=leader_password,
                    password_hash=generate_password_hash(leader_password),
                    full_name=leader_name,
                    role='club_leader'
                )
            else:
                existing = Lecturer.query.filter((Lecturer.username == leader_username) | (Lecturer.email == leader_email)).first()
                if existing:
                    flash('Lecturer leader account already exists.', 'danger')
                    return redirect(url_for('manage_clubs'))
                leader = Lecturer(
                    username=leader_username,
                    email=leader_email,
                    password=leader_password,
                    password_hash=generate_password_hash(leader_password),
                    full_name=leader_name,
                    role='lecturer',
                    employee_id=f'CLUB{int(datetime.utcnow().timestamp())}'
                )

            db.session.add(leader)
            db.session.flush()
            club = Club.query.get_or_404(club_id)
            club.leader_id = leader.id
            club.leader_role = leader_role
            db.session.commit()
            flash('Club leader created and assigned successfully.', 'success')
            return redirect(url_for('manage_clubs'))

    club_leaders = []
    for student in Student.query.filter_by(role='club_leader').order_by(Student.full_name.asc()).all():
        club_leaders.append({'id': student.id, 'name': student.full_name or student.username, 'role': 'club_leader'})
    for lecturer in Lecturer.query.order_by(Lecturer.full_name.asc()).all():
        club_leaders.append({'id': lecturer.id, 'name': lecturer.full_name or lecturer.username, 'role': 'lecturer'})

    clubs = Club.query.order_by(Club.name.asc()).all()
    return render_template('manage_clubs.html', clubs=clubs, club_leaders=club_leaders)

@app.route('/club/<string:slug>/manage', methods=['GET', 'POST'])
@login_required
def club_manage(slug):
    """Club leader or lecturer/admin manages the club content."""
    club = Club.query.filter_by(slug=slug).first_or_404()
    if not club.can_manage(current_user):
        abort(403)

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'create_post':
            title = request.form.get('title', '').strip()
            content = request.form.get('content', '').strip()
            post_type = request.form.get('post_type', 'announcement')
            event_date_value = request.form.get('event_date', '').strip()

            if not title or not content:
                flash('Title and content are required.', 'danger')
                return redirect(url_for('club_manage', slug=club.slug))

            event_date = datetime.strptime(event_date_value, '%Y-%m-%d') if event_date_value else None
            post = ClubPost(
                club_id=club.id,
                title=title,
                content=content,
                post_type=post_type,
                event_date=event_date,
                created_by=current_user.id,
                created_by_role=current_user.role
            )
            db.session.add(post)
            db.session.commit()
            flash('Club post published successfully.', 'success')
            return redirect(url_for('club_manage', slug=club.slug))

        elif action == 'update_club':
            club.description = request.form.get('description', '').strip()
            club.membership_details = request.form.get('membership_details', '').strip()
            db.session.commit()
            flash('Club details updated.', 'success')
            return redirect(url_for('club_manage', slug=club.slug))

    posts = ClubPost.query.filter_by(club_id=club.id).order_by(ClubPost.created_at.desc()).all()
    return render_template('club_manage.html', club=club, posts=posts)

@app.route('/student/change-password', methods=['GET', 'POST'])
@login_required
def change_student_password():
    """Student or club leader can change their password."""
    if current_user.role not in ['student', 'club_leader']:
        abort(403)

    if request.method == 'POST':
        current_password = request.form.get('current_password', '')
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not current_password or not new_password or not confirm_password:
            flash('All password fields are required.', 'danger')
            return redirect(url_for('change_student_password'))

        if current_password != current_user.password and not (current_user.password_hash and check_password_hash(current_user.password_hash, current_password)):
            flash('Current password is incorrect.', 'danger')
            return redirect(url_for('change_student_password'))

        if new_password != confirm_password:
            flash('New passwords do not match.', 'danger')
            return redirect(url_for('change_student_password'))

        if len(new_password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return redirect(url_for('change_student_password'))

        current_user.password = new_password
        current_user.password_hash = generate_password_hash(new_password)
        db.session.commit()
        flash('Password changed successfully.', 'success')
        return redirect(url_for('home'))

    return render_template('student_change_password.html')

@app.route('/hero-banner', methods=['GET', 'POST'])
@login_required
def hero_banner():
    """Lecturer/admin can add or update the homepage hero banner."""
    if current_user.role not in ['lecturer', 'admin']:
        abort(403)

    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        subtitle = request.form.get('subtitle', '').strip()
        button_text = request.form.get('button_text', 'Explore').strip() or 'Explore'
        button_link = request.form.get('button_link', '/events-day').strip() or '/events-day'
        file = request.files.get('image')

        if not title or not subtitle:
            flash('Title and subtitle are required.', 'danger')
            return redirect(url_for('hero_banner'))

        filename_saved = None
        existing = HeroBanner.query.filter_by(active=True).first()
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            filename_saved = f"{timestamp}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename_saved))

        if existing:
            existing.title = title
            existing.subtitle = subtitle
            existing.button_text = button_text
            existing.button_link = button_link
            if filename_saved:
                existing.image = filename_saved
            db.session.commit()
            flash('Hero banner updated successfully.', 'success')
        else:
            banner = HeroBanner(
                title=title,
                subtitle=subtitle,
                image=filename_saved,
                button_text=button_text,
                button_link=button_link,
                created_by=current_user.id
            )
            db.session.add(banner)
            db.session.commit()
            flash('Hero banner created successfully.', 'success')

        return redirect(url_for('home'))

    banner = HeroBanner.query.filter_by(active=True).first()
    return render_template('hero_banner.html', banner=banner)

@app.route('/student/club-leaders')
@login_required
def club_leaders_view():
    """Students can see club leaders and club details."""
    clubs = Club.query.order_by(Club.name.asc()).all()
    return render_template('club_leaders.html', clubs=clubs)

# ==================== ERROR HANDLERS ====================

@app.errorhandler(403)
def forbidden(e):
    return render_template('403.html'), 403

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404

@app.route('/favicon.ico')
def favicon():
    return '', 204

# ==================== INITIALIZE APP ====================

if __name__ == '__main__':
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    with app.app_context():
        db.create_all()

        if not Lecturer.query.get(1):
            default_lecturer = Lecturer(
                id=1,
                username="Lec01",
                email="lecturer01@university.edu",
                password="lec@01",
                password_hash=generate_password_hash("lec@01"),
                full_name="Default Lecturer",
                role='lecturer',
                employee_id="LEC01",
                department="Technology",
                specialization="General",
                phone="0774545850",
                office_location="Main Campus"
            )
            db.session.add(default_lecturer)
            db.session.commit()
            print("✓ Default lecturer created - Username: Lec01, Password: lec@01")

    app.run(debug=True)