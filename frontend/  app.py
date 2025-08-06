import os
from functools import wraps
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import datetime

# تهيئة التطبيق
app = Flask(__name__, static_folder='.', template_folder='.')
app.config['SECRET_KEY'] = 'your_very_secret_key'  # يجب تغيير هذا المفتاح في بيئة الإنتاج
# ==============================================================================
# تم تحديث سلسلة اتصال قاعدة البيانات لاستخدام متغير بيئة
# ==============================================================================
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('https://tbmuunpyrreexwjvvzjg.supabase.co')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ==============================================================================
# نماذج قاعدة البيانات (Database Models)
# ==============================================================================

class UserMixin:
    """A mixin for user-related data."""
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Student(db.Model, UserMixin):
    role = db.Column(db.String(10), default='student')
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    grades = db.relationship('Grade', backref='student', lazy=True)
    attendance = db.relationship('Attendance', backref='student', lazy=True)
    notes = db.relationship('Note', backref='student', lazy=True)

class Teacher(db.Model, UserMixin):
    role = db.Column(db.String(10), default='teacher')
    specialization = db.Column(db.String(100), nullable=True)
    taught_subjects = db.relationship('Subject', backref='teacher', lazy=True)

class Admin(db.Model, UserMixin):
    role = db.Column(db.String(10), default='admin')
    
class Class(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    students = db.relationship('Student', backref='class_info', lazy=True)
    subjects = db.relationship('Subject', backref='class_info', lazy=True)

class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_name = db.Column(db.String(100), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'))
    class_id = db.Column(db.Integer, db.ForeignKey('class.id'))
    grades = db.relationship('Grade', backref='subject', lazy=True)
    attendance = db.relationship('Attendance', backref='subject', lazy=True)

class Grade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    score = db.Column(db.Float, nullable=False)
    grade_type = db.Column(db.String(50), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    date = db.Column(db.DateTime, default=datetime.datetime.utcnow)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    status = db.Column(db.String(20), nullable=False) # حاضر، غائب، متأخر
    date = db.Column(db.Date, default=datetime.date.today)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)

class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student.id'), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('teacher.id'))
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)

# ==============================================================================
# وظائف مساعدة
# ==============================================================================

def login_required(role=None):
    def wrapper(fn):
        @wraps(fn)
        def decorated_view(*args, **kwargs):
            if 'user_id' not in session or 'user_role' not in session:
                return jsonify({'message': 'Unauthorized'}), 401
            if role and session['user_role'] != role:
                return jsonify({'message': 'Forbidden'}), 403
            return fn(*args, **kwargs)
        return decorated_view
    return wrapper

# ==============================================================================
# نقاط API (API Endpoints)
# ==============================================================================

@app.route('/')
def home():
    return redirect(url_for('login_page'))

@app.route('/login.html')
def login_page():
    return render_template('login.html')

@app.route('/student-dashboard.html')
def student_dashboard_page():
    if 'user_role' not in session or session['user_role'] != 'student':
        return redirect(url_for('login_page'))
    return render_template('student-dashboard.html')

@app.route('/teacher-dashboard.html')
def teacher_dashboard_page():
    if 'user_role' not in session or session['user_role'] != 'teacher':
        return redirect(url_for('login_page'))
    return render_template('teacher-dashboard.html')

@app.route('/admin-dashboard.html')
def admin_dashboard_page():
    if 'user_role' not in session or session['user_role'] != 'admin':
        return redirect(url_for('login_page'))
    return render_template('admin-dashboard.html')

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')
    
    student = Student.query.filter_by(email=email).first()
    teacher = Teacher.query.filter_by(email=email).first()
    admin = Admin.query.filter_by(email=email).first()

    user = student or teacher or admin

    if user and user.check_password(password):
        session['user_id'] = user.id
        session['user_role'] = user.role
        return jsonify({'message': 'Login successful', 'role': user.role})
    
    return jsonify({'message': 'Invalid credentials'}), 401

@app.route('/api/logout', methods=['GET'])
def logout():
    session.pop('user_id', None)
    session.pop('user_role', None)
    return jsonify({'message': 'Logout successful'})

# API لوحة تحكم الطالب
@app.route('/api/dashboard/student', methods=['GET'])
@login_required(role='student')
def student_dashboard():
    student = Student.query.get(session['user_id'])
    class_info = Class.query.get(student.class_id)
    subjects = [
        {'id': s.id, 'subject_name': s.subject_name}
        for s in Subject.query.filter_by(class_id=student.class_id).all()
    ]
    grades = [
        {'subject': g.subject.subject_name, 'score': g.score, 'type': g.grade_type, 'date': g.date.strftime('%Y-%m-%d')}
        for g in student.grades
    ]
    attendance = [
        {'subject': a.subject.subject_name, 'status': a.status, 'date': a.date.strftime('%Y-%m-%d')}
        for a in student.attendance
    ]
    notes = [
        {'content': n.content, 'created_at': n.created_at.strftime('%Y-%m-%d')}
        for n in student.notes
    ]
    
    return jsonify({
        'first_name': student.first_name,
        'last_name': student.last_name,
        'class_name': class_info.name,
        'subjects': subjects,
        'grades': grades,
        'attendance': attendance,
        'notes': notes
    })

# API لوحة تحكم المعلم
@app.route('/api/dashboard/teacher', methods=['GET'])
@login_required(role='teacher')
def teacher_dashboard():
    teacher = Teacher.query.get(session['user_id'])
    subjects = Subject.query.filter_by(teacher_id=teacher.id).all()
    classes = []
    
    for subject in subjects:
        class_info = Class.query.get(subject.class_id)
        if class_info and class_info.id not in [c['id'] for c in classes]:
            class_data = {
                'id': class_info.id,
                'name': class_info.name,
                'students': [{'id': s.id, 'first_name': s.first_name, 'last_name': s.last_name} for s in class_info.students]
            }
            classes.append(class_data)
            
    return jsonify({
        'first_name': teacher.first_name,
        'last_name': teacher.last_name,
        'email': teacher.email,
        'specialization': teacher.specialization,
        'classes': classes
    })

# API لوحة تحكم المدير
@app.route('/api/dashboard/admin', methods=['GET'])
@login_required(role='admin')
def admin_dashboard():
    admin = Admin.query.get(session['user_id'])
    total_students = Student.query.count()
    total_teachers = Teacher.query.count()
    total_classes = Class.query.count()
    classes = [{'id': c.id, 'name': c.name} for c in Class.query.all()]
    
    return jsonify({
        'first_name': admin.first_name,
        'last_name': admin.last_name,
        'total_students': total_students,
        'total_teachers': total_teachers,
        'total_classes': total_classes,
        'classes': classes
    })

# APIs لإدارة المعلمين للدرجات والحضور والملاحظات
@app.route('/api/teacher/grades', methods=['POST'])
@login_required(role='teacher')
def add_grade():
    data = request.json
    grade = Grade(
        student_id=data['student_id'],
        subject_id=data['subject_id'],
        grade_type=data['grade_type'],
        score=data['score']
    )
    db.session.add(grade)
    db.session.commit()
    return jsonify({'message': 'Grade added successfully'})

@app.route('/api/teacher/attendance', methods=['POST'])
@login_required(role='teacher')
def add_attendance():
    data = request.json
    attendance = Attendance(
        student_id=data['student_id'],
        subject_id=data['subject_id'],
        status=data['status']
    )
    db.session.add(attendance)
    db.session.commit()
    return jsonify({'message': 'Attendance recorded successfully'})

@app.route('/api/teacher/notes', methods=['POST'])
@login_required(role='teacher')
def add_note():
    data = request.json
    note = Note(
        student_id=data['student_id'],
        content=data['note_content'],
        teacher_id=session['user_id']
    )
    db.session.add(note)
    db.session.commit()
    return jsonify({'message': 'Note added successfully'})
    
# APIs لإدارة المدير للمستخدمين والفصول
@app.route('/api/admin/add-student', methods=['POST'])
@login_required(role='admin')
def add_student():
    data = request.json
    student = Student(
        first_name=data['first_name'],
        last_name=data['last_name'],
        email=data['email'],
        class_id=data['class_id']
    )
    student.set_password(data['password'])
    db.session.add(student)
    db.session.commit()
    return jsonify({'message': 'Student added successfully'})

@app.route('/api/admin/add-teacher', methods=['POST'])
@login_required(role='admin')
def add_teacher():
    data = request.json
    teacher = Teacher(
        first_name=data['first_name'],
        last_name=data['last_name'],
        email=data['email'],
        specialization=data['specialization']
    )
    teacher.set_password(data['password'])
    db.session.add(teacher)
    db.session.commit()
    return jsonify({'message': 'Teacher added successfully'})

@app.route('/api/admin/add-class', methods=['POST'])
@login_required(role='admin')
def add_class():
    data = request.json
    new_class = Class(name=data['class_name'])
    db.session.add(new_class)
    db.session.commit()
    return jsonify({'message': 'Class added successfully'})

@app.route('/api/admin/add-subject', methods=['POST'])
@login_required(role='admin')
def add_subject():
    data = request.json
    subject = Subject(
        subject_name=data['subject_name']
    )
    db.session.add(subject)
    db.session.commit()
    return jsonify({'message': 'Subject added successfully'})
    
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

        # إنشاء مستخدمين افتراضيين للبدء
        if not Admin.query.filter_by(email='admin@school.com').first():
            admin = Admin(first_name='Admin', last_name='User', email='admin@school.com')
            admin.set_password('123456')
            db.session.add(admin)
            db.session.commit()
            
        if not Teacher.query.filter_by(email='teacher@school.com').first():
            teacher = Teacher(first_name='Teacher', last_name='User', email='teacher@school.com', specialization='Science')
            teacher.set_password('123456')
            db.session.add(teacher)
            db.session.commit()

        if not Student.query.filter_by(email='student@school.com').first():
            new_class = Class.query.filter_by(name='Class 1').first()
            if not new_class:
                new_class = Class(name='Class 1')
                db.session.add(new_class)
                db.session.commit()

            student = Student(first_name='Student', last_name='User', email='student@school.com', class_id=new_class.id)
            student.set_password('123456')
            db.session.add(student)
            db.session.commit()
            
    app.run()