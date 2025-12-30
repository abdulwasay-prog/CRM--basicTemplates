# app.py - Main Flask Application
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date, timedelta
import json
from collections import defaultdict
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SESSION_SECRET', 'your-secret-key-here')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///crm.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Database Models
class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    position = db.Column(db.String(100), nullable=False)
    department = db.Column(db.String(100), nullable=False)
    hire_date = db.Column(db.Date, nullable=False)
    phone = db.Column(db.String(20))
    is_admin = db.Column(db.Boolean, default=False)
    attendance = db.relationship('Attendance', backref='employee', lazy=True)
    tasks = db.relationship('Task', backref='assigned_employee', lazy=True)

class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    company = db.Column(db.String(100))
    address = db.Column(db.Text)
    created_date = db.Column(db.Date, default=date.today)
    projects = db.relationship('Project', backref='client', lazy=True)

class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    client_id = db.Column(db.Integer, db.ForeignKey('client.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    deadline = db.Column(db.Date)
    status = db.Column(db.String(50), default='Active')  # Active, Completed, On Hold
    budget = db.Column(db.Float)
    tasks = db.relationship('Task', backref='project', lazy=True)
    files = db.relationship('File', backref='project', lazy=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    assigned_to = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    priority = db.Column(db.String(20), default='Medium')  # Low, Medium, High
    status = db.Column(db.String(50), default='Pending')  # Pending, In Progress, Completed
    created_date = db.Column(db.Date, default=date.today)
    due_date = db.Column(db.Date)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    check_in = db.Column(db.Time)
    check_out = db.Column(db.Time)
    hours_worked = db.Column(db.Float, default=0)

class File(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(200), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    upload_date = db.Column(db.DateTime, default=datetime.utcnow)

# Authentication Decorator
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
@login_required
def dashboard():
    # Dashboard statistics
    total_employees = Employee.query.count()
    total_clients = Client.query.count()
    total_projects = Project.query.count()
    
    # Active projects
    active_projects = Project.query.filter_by(status='Active').count()
    
    # Recent tasks
    recent_tasks = Task.query.order_by(Task.created_date.desc()).limit(5).all()
    
    # Employee attendance for the current month
    current_month = date.today().month
    current_year = date.today().year
    
    # Project status distribution for chart
    project_status = db.session.query(
        Project.status, 
        db.func.count(Project.id)
    ).group_by(Project.status).all()
    
    # Task status distribution for chart
    task_status = db.session.query(
        Task.status, 
        db.func.count(Task.id)
    ).group_by(Task.status).all()
    
    # Employee performance (tasks completed)
    employee_performance = db.session.query(
        Employee.name,
        db.func.count(Task.id)
    ).join(Task, Task.assigned_to == Employee.id)\
     .filter(Task.status == 'Completed')\
     .group_by(Employee.id)\
     .order_by(db.func.count(Task.id).desc())\
     .limit(5).all()
    
    return render_template('dashboard.html', 
                         total_employees=total_employees,
                         total_clients=total_clients,
                         total_projects=total_projects,
                         active_projects=active_projects,
                         recent_tasks=recent_tasks,
                         project_status=json.dumps(dict(project_status)),
                         task_status=json.dumps(dict(task_status)),
                         employee_performance=employee_performance)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        employee = Employee.query.filter_by(email=email).first()
        
        if employee and password and check_password_hash(employee.password, password):
            session['user_id'] = employee.id
            session['user_name'] = employee.name
            session['is_admin'] = employee.is_admin
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password. Please try again.', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/employees')
@login_required
def employees():
    all_employees = Employee.query.all()
    return render_template('employees.html', employees=all_employees)

@app.route('/clients')
@login_required
def clients():
    all_clients = Client.query.all()
    return render_template('clients.html', clients=all_clients)

@app.route('/projects')
@login_required
def projects():
    all_projects = Project.query.all()
    return render_template('projects.html', projects=all_projects)

@app.route('/tasks')
@login_required
def tasks():
    all_tasks = Task.query.all()
    employees = Employee.query.all()
    projects = Project.query.all()
    return render_template('tasks.html', tasks=all_tasks, employees=employees, projects=projects)

@app.route('/attendance')
@login_required
def attendance():
    # Get attendance for the current user
    user_attendance = Attendance.query.filter_by(employee_id=session['user_id'])\
                                     .order_by(Attendance.date.desc())\
                                     .limit(30).all()
    return render_template('attendance.html', attendance=user_attendance)

# API endpoints for AJAX requests
@app.route('/api/task_status/<int:task_id>', methods=['POST'])
@login_required
def update_task_status(task_id):
    task = Task.query.get_or_404(task_id)
    if request.json:
        new_status = request.json.get('status')
        task.status = new_status
        db.session.commit()
        return jsonify({'success': True, 'new_status': new_status})
    return jsonify({'success': False, 'error': 'No data provided'})

@app.route('/api/project_stats')
@login_required
def project_stats():
    # Return data for charts
    project_status = db.session.query(
        Project.status, 
        db.func.count(Project.id)
    ).group_by(Project.status).all()
    
    return jsonify(dict(project_status))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        
        # Create admin user if not exists
        if not Employee.query.filter_by(email='admin@crm.com').first():
            admin = Employee(
                name='Admin User',
                email='admin@crm.com',
                password=generate_password_hash('admin123'),
                position='Administrator',
                department='Management',
                hire_date=date.today(),
                phone='123-456-7890',
                is_admin=True
            )
            db.session.add(admin)
            db.session.commit()
    
    app.run(host='0.0.0.0', port=5000, debug=True)