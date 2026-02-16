import os
import pymysql
pymysql.install_as_MySQLdb()
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from config import Config
from model import db, Post, GalleryImage, Student, Lecturer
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
    return render_template('home.html', posts=posts, gallery_preview=gallery_preview)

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
    page = request.args.get('page', 1, type=int)
    images = GalleryImage.query.order_by(GalleryImage.uploaded_at.desc()).paginate(page=page, per_page=12)
    return render_template('gallery.html', images=images)

@app.route('/download-image/<int:image_id>')
@login_required
def download_image(image_id):
    """Download gallery image for students"""
    # Allow students and lecturers (and admins) to download images
    if current_user.role not in ['student', 'lecturer', 'admin']:
        abort(403)
    
    image = GalleryImage.query.get_or_404(image_id)
    return send_from_directory(
        app.config['UPLOAD_FOLDER'],
        image.filename,
        as_attachment=True
    )

@app.route('/search')
@login_required
def search():
    """Search posts by title or content"""
    page = request.args.get('page', 1, type=int)
    q = request.args.get('q', '').strip()
    if q:
        posts = Post.query.filter(
            (Post.title.ilike(f'%{q}%')) | (Post.content.ilike(f'%{q}%'))
        ).order_by(Post.date_posted.desc()).paginate(page=page, per_page=9)
    else:
        posts = Post.query.paginate(page=page, per_page=9)
    return render_template('category.html', posts=posts, category=f"Search results for '{q}'")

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
        elif selected_role == 'student':
            user = Student.query.filter_by(username=username).first()

        if user and ( (hasattr(user, 'password') and user.password == password) or (hasattr(user, 'password_hash') and user.password_hash and check_password_hash(user.password_hash, password)) ):
            if user.role != selected_role:
                flash('Invalid user type for this account', 'danger')
                return render_template('login.html')

            login_user(user)
            flash('Logged in successfully!', 'success')

            if user.role == 'lecturer':
                return redirect(url_for('manage_students'))
            else:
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
    """Lecturer page to create student accounts"""
    if current_user.role != 'lecturer':
        abort(403)
    
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        roll_number = request.form.get('roll_number', '').strip()
        department = request.form.get('department', '').strip()
        semester = request.form.get('semester', '')
        phone = request.form.get('phone', '').strip()
        
        # Validation
        if not all([full_name, email, username, password, roll_number, department]):
            flash('Please fill all required fields!', 'danger')
            return redirect(url_for('manage_students'))
        
        # Check username/email/roll uniqueness across students and lecturers
        if Student.query.filter((Student.username == username) | (Student.email == email) | (Student.roll_number == roll_number)).first() or Lecturer.query.filter((Lecturer.username == username) | (Lecturer.email == email)).first():
            flash('Username, email or roll number already exists!', 'danger')
            return redirect(url_for('manage_students'))

        # Create new student (store visible password as requested and also store hash)
        hashed = generate_password_hash(password)
        new_student = Student(
            username=username,
            email=email,
            password=password,
            password_hash=hashed,
            full_name=full_name,
            role='student',
            roll_number=roll_number,
            department=department,
            semester=int(semester) if semester else None,
            phone=phone
        )
        db.session.add(new_student)
        db.session.commit()

        flash(f'Student account created successfully! Username: {username}, Password: {password}', 'success')
        return redirect(url_for('manage_students'))
    
    # Get all students
    students = Student.query.all()
    return render_template('manage_students.html', students=students)
    
    return render_template('lecturer_signup.html')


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
    # Only lecturers and admins may upload gallery images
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
    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Recreate database tables (drops all existing tables) and insert default lecturer
    with app.app_context():
        db.drop_all()
        db.create_all()

        # Insert default lecturer with requested defaults (id=1)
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