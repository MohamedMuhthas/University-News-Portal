from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, TextAreaField, SelectField, FileField, IntegerField
from wtforms.validators import DataRequired, Length, Email, EqualTo

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])

class StudentSignupForm(FlaskForm):
    full_name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    username = StringField('Username', validators=[DataRequired(), Length(min=3)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    roll_number = StringField('Roll Number', validators=[DataRequired()])
    department = StringField('Department', validators=[DataRequired()])
    semester = IntegerField('Semester', validators=[DataRequired()])
    phone = StringField('Phone Number')

class LecturerSignupForm(FlaskForm):
    full_name = StringField('Full Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    username = StringField('Username', validators=[DataRequired(), Length(min=3)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password')])
    employee_id = StringField('Employee ID', validators=[DataRequired()])
    department = StringField('Department', validators=[DataRequired()])
    specialization = StringField('Specialization')
    phone = StringField('Phone Number')
    office_location = StringField('Office Location')

class PostForm(FlaskForm):
    title = StringField('Title', validators=[DataRequired()])
    category = SelectField('Category', choices=[('Education','Education'),('Sports','Sports'),('Events','Events')])
    cover_image = FileField('Cover Image')
    content = TextAreaField('Content', validators=[DataRequired()])
