#!/usr/bin/env python3
"""
Student Management System - Tkinter Desktop App
Works offline, syncs with Django backend when online
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import sqlite3
from datetime import datetime, date
import json
import os
import threading
import requests
from dataclasses import dataclass
from typing import List, Dict, Optional
import hashlib

# For reports
try:
    import pandas as pd
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    print("ReportLab not installed. PDF export disabled.")

class DatabaseManager:
    """Manages local SQLite database for offline operation"""
    
    def __init__(self, db_path="school_local.db"):
        self.db_path = db_path
        self.conn = None
        self.cursor = None
        self.init_database()
    
    def connect(self):
        """Create database connection"""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.cursor = self.conn.cursor()
    
    def disconnect(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
    
    def init_database(self):
        """Initialize all database tables"""
        self.connect()
        
        # Students table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                admission_number TEXT UNIQUE,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                class_name TEXT,
                section TEXT,
                roll_number INTEGER,
                date_of_birth TEXT,
                gender TEXT,
                phone TEXT,
                email TEXT,
                address TEXT,
                father_name TEXT,
                mother_name TEXT,
                parent_phone TEXT,
                parent_email TEXT,
                is_active INTEGER DEFAULT 1,
                synced INTEGER DEFAULT 0,
                last_modified TEXT,
                created_at TEXT
            )
        ''')
        
        # Teachers table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS teachers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                employee_id TEXT UNIQUE,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                qualification TEXT,
                specialization TEXT,
                phone TEXT,
                email TEXT,
                hire_date TEXT,
                synced INTEGER DEFAULT 0,
                last_modified TEXT
            )
        ''')
        
        # Attendance table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                student_id INTEGER,
                student_server_id INTEGER,
                date TEXT,
                status TEXT,
                remarks TEXT,
                synced INTEGER DEFAULT 0,
                FOREIGN KEY (student_id) REFERENCES students (id)
            )
        ''')
        
        # Exams table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS exams (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                exam_name TEXT,
                exam_type TEXT,
                class_name TEXT,
                subject_name TEXT,
                total_marks INTEGER,
                passing_marks INTEGER,
                exam_date TEXT,
                synced INTEGER DEFAULT 0
            )
        ''')
        
        # Exam Results table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS exam_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                server_id INTEGER,
                student_id INTEGER,
                exam_id INTEGER,
                marks_obtained REAL,
                percentage REAL,
                grade TEXT,
                remarks TEXT,
                synced INTEGER DEFAULT 0,
                FOREIGN KEY (student_id) REFERENCES students (id),
                FOREIGN KEY (exam_id) REFERENCES exams (id)
            )
        ''')
        
        # Sync log table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS sync_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sync_date TEXT,
                table_name TEXT,
                records_synced INTEGER,
                status TEXT,
                error_message TEXT
            )
        ''')
        
        # Settings table
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT
            )
        ''')
        
        self.conn.commit()
        self.disconnect()
    
    def execute_query(self, query, params=None, fetch_one=False, fetch_all=False):
        """Execute SQL query safely"""
        self.connect()
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            
            result = None
            if fetch_one:
                result = self.cursor.fetchone()
            elif fetch_all:
                result = self.cursor.fetchall()
            
            self.conn.commit()
            return result
        except Exception as e:
            print(f"Database error: {e}")
            return None
        finally:
            self.disconnect()
    
    # Student CRUD operations
    def add_student(self, student_data):
        """Add new student to local database"""
        query = '''
            INSERT INTO students (
                admission_number, first_name, last_name, class_name, section,
                roll_number, date_of_birth, gender, phone, email, address,
                father_name, mother_name, parent_phone, parent_email,
                is_active, synced, last_modified, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        '''
        params = (
            student_data['admission_number'], student_data['first_name'],
            student_data['last_name'], student_data['class_name'], student_data.get('section', ''),
            student_data.get('roll_number'), student_data.get('date_of_birth'),
            student_data.get('gender'), student_data.get('phone', ''),
            student_data.get('email', ''), student_data.get('address', ''),
            student_data.get('father_name', ''), student_data.get('mother_name', ''),
            student_data['parent_phone'], student_data.get('parent_email', ''),
            1, 0, datetime.now().isoformat(), datetime.now().isoformat()
        )
        return self.execute_query(query, params)
    
    def get_students(self, class_name=None, search_term=None):
        """Get students with optional filters"""
        query = "SELECT * FROM students WHERE is_active = 1"
        params = []
        
        if class_name:
            query += " AND class_name = ?"
            params.append(class_name)
        
        if search_term:
            query += " AND (first_name LIKE ? OR last_name LIKE ? OR admission_number LIKE ?)"
            search_pattern = f"%{search_term}%"
            params.extend([search_pattern, search_pattern, search_pattern])
        
        query += " ORDER BY class_name, roll_number, first_name"
        return self.execute_query(query, params, fetch_all=True)
    
    def update_student(self, student_id, student_data):
        """Update student record"""
        query = '''
            UPDATE students SET
                first_name=?, last_name=?, class_name=?, section=?,
                roll_number=?, date_of_birth=?, gender=?, phone=?,
                email=?, address=?, father_name=?, mother_name=?,
                parent_phone=?, parent_email=?, last_modified=?, synced=0
            WHERE id=?
        '''
        params = (
            student_data['first_name'], student_data['last_name'],
            student_data['class_name'], student_data.get('section', ''),
            student_data.get('roll_number'), student_data.get('date_of_birth'),
            student_data.get('gender'), student_data.get('phone', ''),
            student_data.get('email', ''), student_data.get('address', ''),
            student_data.get('father_name', ''), student_data.get('mother_name', ''),
            student_data['parent_phone'], student_data.get('parent_email', ''),
            datetime.now().isoformat(), student_id
        )
        return self.execute_query(query, params)
    
    def delete_student(self, student_id):
        """Soft delete student"""
        query = "UPDATE students SET is_active=0, synced=0 WHERE id=?"
        return self.execute_query(query, (student_id,))
    
    # Attendance operations
    def save_attendance(self, attendance_data):
        """Save attendance record"""
        query = '''
            INSERT OR REPLACE INTO attendance (
                student_id, date, status, remarks, synced
            ) VALUES (?, ?, ?, ?, 0)
        '''
        params = (
            attendance_data['student_id'], attendance_data['date'],
            attendance_data['status'], attendance_data.get('remarks', '')
        )
        return self.execute_query(query, params)
    
    def get_attendance(self, class_name, date_str):
        """Get attendance for a class on specific date"""
        query = '''
            SELECT s.id, s.first_name, s.last_name, a.status, a.remarks
            FROM students s
            LEFT JOIN attendance a ON s.id = a.student_id AND a.date = ?
            WHERE s.class_name = ? AND s.is_active = 1
            ORDER BY s.roll_number, s.first_name
        '''
        return self.execute_query(query, (date_str, class_name), fetch_all=True)
    
    def get_attendance_report(self, class_name, start_date, end_date):
        """Get attendance report for date range"""
        query = '''
            SELECT s.first_name, s.last_name, a.date, a.status
            FROM students s
            JOIN attendance a ON s.id = a.student_id
            WHERE s.class_name = ? AND a.date BETWEEN ? AND ?
            ORDER BY s.first_name, a.date
        '''
        return self.execute_query(query, (class_name, start_date, end_date), fetch_all=True)
    
    # Exam operations
    def add_exam(self, exam_data):
        """Add new exam"""
        query = '''
            INSERT INTO exams (
                exam_name, exam_type, class_name, subject_name,
                total_marks, passing_marks, exam_date, synced
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
        '''
        params = (
            exam_data['exam_name'], exam_data['exam_type'],
            exam_data['class_name'], exam_data['subject_name'],
            exam_data['total_marks'], exam_data['passing_marks'],
            exam_data['exam_date']
        )
        return self.execute_query(query, params)
    
    def save_results(self, results_data):
        """Save exam results"""
        query = '''
            INSERT OR REPLACE INTO exam_results (
                student_id, exam_id, marks_obtained, percentage, grade, remarks, synced
            ) VALUES (?, ?, ?, ?, ?, ?, 0)
        '''
        for result in results_data:
            params = (
                result['student_id'], result['exam_id'], result['marks_obtained'],
                result['percentage'], result['grade'], result.get('remarks', '')
            )
            self.execute_query(query, params)
    
    def get_results_with_ranking(self, exam_id):
        """Get results with position ranking"""
        query = '''
            SELECT er.*, s.first_name, s.last_name, s.class_name,
                   e.exam_name, e.total_marks
            FROM exam_results er
            JOIN students s ON er.student_id = s.id
            JOIN exams e ON er.exam_id = e.id
            WHERE er.exam_id = ?
            ORDER BY er.marks_obtained DESC
        '''
        results = self.execute_query(query, (exam_id,), fetch_all=True)
        
        # Add position
        for idx, result in enumerate(results, 1):
            result = dict(result)
            result['position'] = idx
            result['position_color'] = self.get_position_color(idx)
            yield result
    
    def get_position_color(self, position):
        if position == 1:
            return '#FFD700'
        elif position == 2:
            return '#C0C0C0'
        elif position == 3:
            return '#CD7F32'
        return '#FFFFFF'
    
    def calculate_grade(self, percentage):
        """Calculate grade based on percentage"""
        if percentage >= 90:
            return 'A+', '#00C853'
        elif percentage >= 80:
            return 'A', '#00E676'
        elif percentage >= 70:
            return 'B', '#FFEB3B'
        elif percentage >= 60:
            return 'C', '#FF9800'
        elif percentage >= 50:
            return 'D', '#FF5722'
        elif percentage >= 40:
            return 'E', '#F44336'
        else:
            return 'F', '#D32F2F'
    
    # Sync operations
    def get_unsynced_records(self, table_name):
        """Get records that need to be synced"""
        query = f"SELECT * FROM {table_name} WHERE synced = 0"
        return self.execute_query(query, fetch_all=True)
    
    def mark_synced(self, table_name, record_ids):
        """Mark records as synced"""
        if not record_ids:
            return
        placeholders = ','.join('?' * len(record_ids))
        query = f"UPDATE {table_name} SET synced = 1 WHERE id IN ({placeholders})"
        self.execute_query(query, record_ids)
    
    def add_sync_log(self, table_name, records_count, status, error=None):
        """Log sync activity"""
        query = '''
            INSERT INTO sync_log (sync_date, table_name, records_synced, status, error_message)
            VALUES (?, ?, ?, ?, ?)
        '''
        params = (datetime.now().isoformat(), table_name, records_count, status, error)
        self.execute_query(query, params)
    
    # Settings
    def get_setting(self, key, default=None):
        """Get setting value"""
        result = self.execute_query("SELECT value FROM settings WHERE key = ?", (key,), fetch_one=True)
        return result['value'] if result else default
    
    def set_setting(self, key, value):
        """Set setting value"""
        query = "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)"
        self.execute_query(query, (key, value, datetime.now().isoformat()))

class SyncManager:
    """Handles synchronization with Django backend"""
    
    def __init__(self, db_manager, server_url=None):
        self.db = db_manager
        self.server_url = server_url or db_manager.get_setting('server_url', '')
        self.token = db_manager.get_setting('auth_token', '')
        self.device_id = self.get_device_id()
    
    def get_device_id(self):
        """Get unique device ID"""
        device_id = self.db.get_setting('device_id')
        if not device_id:
            import uuid
            device_id = str(uuid.uuid4())
            self.db.set_setting('device_id', device_id)
        return device_id
    
    def set_server_config(self, server_url, username, password):
        """Configure server connection and get token"""
        try:
            # Attempt login
            response = requests.post(
                f"{server_url}/api/token/",
                json={'username': username, 'password': password},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                self.token = data['access']
                self.server_url = server_url
                
                # Save settings
                self.db.set_setting('server_url', server_url)
                self.db.set_setting('auth_token', self.token)
                self.db.set_setting('username', username)
                
                return True, "Connected successfully!"
            else:
                return False, "Invalid credentials"
                
        except requests.exceptions.RequestException as e:
            return False, f"Connection failed: {str(e)}"
    
    def sync_to_server(self, progress_callback=None):
        """Sync local data to server"""
        results = {'students': 0, 'attendance': 0, 'results': 0, 'errors': []}
        
        # Sync students
        unsynced_students = self.db.get_unsynced_records('students')
        if unsynced_students:
            if progress_callback:
                progress_callback(f"Syncing {len(unsynced_students)} students...")
            
            students_data = [dict(student) for student in unsynced_students]
            # Remove local fields before sending
            for student in students_data:
                student.pop('id', None)
                student.pop('synced', None)
                student.pop('last_modified', None)
            
            try:
                response = requests.post(
                    f"{self.server_url}/api/sync/sync_students/",
                    headers={'Authorization': f'Bearer {self.token}'},
                    json={'students': students_data, 'device_id': self.device_id},
                    timeout=30
                )
                
                if response.status_code == 200:
                    # Mark as synced
                    student_ids = [s['id'] for s in unsynced_students]
                    self.db.mark_synced('students', student_ids)
                    results['students'] = len(unsynced_students)
                    self.db.add_sync_log('students', len(unsynced_students), 'success')
                else:
                    error_msg = f"Student sync failed: {response.text}"
                    results['errors'].append(error_msg)
                    self.db.add_sync_log('students', len(unsynced_students), 'failed', error_msg)
            except Exception as e:
                error_msg = f"Student sync error: {str(e)}"
                results['errors'].append(error_msg)
                self.db.add_sync_log('students', len(unsynced_students), 'failed', error_msg)
        
        # Sync attendance
        unsynced_attendance = self.db.get_unsynced_records('attendance')
        if unsynced_attendance:
            if progress_callback:
                progress_callback(f"Syncing {len(unsynced_attendance)} attendance records...")
            
            attendance_data = []
            for att in unsynced_attendance:
                att_dict = dict(att)
                # Get student server ID if available
                student = self.db.execute_query(
                    "SELECT server_id FROM students WHERE id = ?", 
                    (att_dict['student_id'],), 
                    fetch_one=True
                )
                if student and student['server_id']:
                    att_dict['student_id'] = student['server_id']
                attendance_data.append(att_dict)
            
            try:
                response = requests.post(
                    f"{self.server_url}/api/sync/sync_attendance/",
                    headers={'Authorization': f'Bearer {self.token}'},
                    json={'attendance': attendance_data, 'device_id': self.device_id},
                    timeout=30
                )
                
                if response.status_code == 200:
                    att_ids = [a['id'] for a in unsynced_attendance]
                    self.db.mark_synced('attendance', att_ids)
                    results['attendance'] = len(unsynced_attendance)
                    self.db.add_sync_log('attendance', len(unsynced_attendance), 'success')
            except Exception as e:
                error_msg = f"Attendance sync error: {str(e)}"
                results['errors'].append(error_msg)
                self.db.add_sync_log('attendance', len(unsynced_attendance), 'failed', error_msg)
        
        # Sync results
        unsynced_results = self.db.get_unsynced_records('exam_results')
        if unsynced_results:
            if progress_callback:
                progress_callback(f"Syncing {len(unsynced_results)} results...")
            
            results_data = [dict(r) for r in unsynced_results]
            
            try:
                response = requests.post(
                    f"{self.server_url}/api/results/bulk_create/",
                    headers={'Authorization': f'Bearer {self.token}'},
                    json={'results': results_data},
                    timeout=30
                )
                
                if response.status_code == 200:
                    result_ids = [r['id'] for r in unsynced_results]
                    self.db.mark_synced('exam_results', result_ids)
                    results['results'] = len(unsynced_results)
            except Exception as e:
                results['errors'].append(f"Results sync error: {str(e)}")
        
        return results
    
    def sync_from_server(self, progress_callback=None):
        """Download latest data from server"""
        try:
            # Get last sync time
            last_sync = self.db.get_setting('last_sync_time', '2000-01-01')
            
            if progress_callback:
                progress_callback("Downloading students from server...")
            
            # Download students
            response = requests.get(
                f"{self.server_url}/api/students/",
                headers={'Authorization': f'Bearer {self.token}'},
                params={'updated_after': last_sync},
                timeout=30
            )
            
            if response.status_code == 200:
                students = response.json()
                for student in students:
                    # Check if student exists locally
                    existing = self.db.execute_query(
                        "SELECT id FROM students WHERE server_id = ?",
                        (student['id'],),
                        fetch_one=True
                    )
                    
                    if existing:
                        # Update existing
                        self.db.execute_query("""
                            UPDATE students SET
                                first_name=?, last_name=?, class_name=?, section=?,
                                roll_number=?, parent_phone=?, synced=1
                            WHERE server_id=?
                        """, (
                            student['first_name'], student['last_name'],
                            student['class_name'], student.get('section', ''),
                            student.get('roll_number'), student.get('parent_phone'),
                            student['id']
                        ))
                    else:
                        # Insert new
                        self.db.execute_query("""
                            INSERT INTO students (
                                server_id, admission_number, first_name, last_name,
                                class_name, section, roll_number, parent_phone,
                                parent_email, synced
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                        """, (
                            student['id'], student.get('admission_number'),
                            student['first_name'], student['last_name'],
                            student['class_name'], student.get('section', ''),
                            student.get('roll_number'), student.get('parent_phone'),
                            student.get('parent_email', '')
                        ))
                
                if progress_callback:
                    progress_callback(f"Downloaded {len(students)} students")
            
            # Update last sync time
            self.db.set_setting('last_sync_time', datetime.now().isoformat())
            self.db.add_sync_log('download', len(students) if students else 0, 'success')
            
            return True, "Sync completed successfully"
            
        except Exception as e:
            return False, f"Sync failed: {str(e)}"
    
    def test_connection(self):
        """Test server connection"""
        try:
            response = requests.get(
                f"{self.server_url}/api/students/",
                headers={'Authorization': f'Bearer {self.token}'},
                timeout=5
            )
            return response.status_code == 200
        except:
            return False

class StudentManagementApp:
    """Main Tkinter Application"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("🏫 Student Management System v2.0")
        self.root.geometry("1400x850")
        
        # Set icon if available
        try:
            self.root.iconbitmap('school.ico')
        except:
            pass
        
        # Initialize database
        self.db = DatabaseManager()
        
        # Initialize sync manager
        self.sync_manager = SyncManager(self.db)
        
        # Colors
        self.colors = {
            'primary': '#667eea',
            'secondary': '#764ba2',
            'success': '#4CAF50',
            'danger': '#f44336',
            'warning': '#ff9800',
            'info': '#2196F3',
            'dark': '#333',
            'light': '#f5f7fa'
        }
        
        # Setup UI
        self.setup_styles()
        self.create_menu_bar()
        self.create_status_bar()
        self.create_notebook()
        
        # Check connection status
        self.update_connection_status()
        
        # Start periodic sync check
        self.start_auto_sync()
    
    def setup_styles(self):
        """Configure ttk styles"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Configure custom styles
        style.configure('Primary.TButton', 
                       background=self.colors['primary'],
                       foreground='white',
                       padding=10)
        
        style.configure('Success.TButton',
                       background=self.colors['success'],
                       foreground='white')
        
        style.configure('Danger.TButton',
                       background=self.colors['danger'],
                       foreground='white')
    
    def create_menu_bar(self):
        """Create application menu bar"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # File menu
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Backup Database", command=self.backup_database)
        file_menu.add_command(label="Restore Database", command=self.restore_database)
        file_menu.add_separator()
        file_menu.add_command(label="Export to Excel", command=self.export_to_excel)
        file_menu.add_command(label="Export to PDF", command=self.export_to_pdf)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.root.quit)
        
        # Sync menu
        sync_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Sync", menu=sync_menu)
        sync_menu.add_command(label="Configure Server", command=self.configure_server)
        sync_menu.add_command(label="Sync Now", command=self.sync_now)
        sync_menu.add_separator()
        sync_menu.add_command(label="View Sync Log", command=self.view_sync_log)
        
        # Reports menu
        reports_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Reports", menu=reports_menu)
        reports_menu.add_command(label="Attendance Report", command=self.attendance_report)
        reports_menu.add_command(label="Result Report", command=self.result_report)
        reports_menu.add_command(label="Class Performance", command=self.class_performance_report)
        
        # Help menu
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="User Manual", command=self.show_manual)
        help_menu.add_command(label="About", command=self.show_about)
    
    def create_status_bar(self):
        """Create status bar at bottom"""
        self.status_bar = tk.Frame(self.root, height=30, bg='#f0f0f0')
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)
        
        self.status_label = tk.Label(self.status_bar, text="Ready", bg='#f0f0f0')
        self.status_label.pack(side=tk.LEFT, padx=10)
        
        self.connection_status = tk.Label(self.status_bar, text="● Offline", bg='#f0f0f0', fg='red')
        self.connection_status.pack(side=tk.RIGHT, padx=10)
        
        self.sync_status = tk.Label(self.status_bar, text="", bg='#f0f0f0', fg='blue')
        self.sync_status.pack(side=tk.RIGHT, padx=10)
    
    def create_notebook(self):
        """Create main tabbed interface"""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Create tabs
        self.create_dashboard_tab()
        self.create_student_tab()
        self.create_attendance_tab()
        self.create_results_tab()
        self.create_timetable_tab()
        self.create_reports_tab()
    
    def create_dashboard_tab(self):
        """Dashboard with statistics"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="📊 Dashboard")
        
        # Stats frame
        stats_frame = tk.Frame(tab)
        stats_frame.pack(fill='x', padx=20, pady=20)
        
        # Get statistics
        total_students = len(self.db.get_students() or [])
        total_classes = len(set([s['class_name'] for s in (self.db.get_students() or []) if s['class_name']]))
        
        # Stats cards
        stats = [
            ("Total Students", total_students, "📚", self.colors['primary']),
            ("Total Classes", total_classes, "🏫", self.colors['success']),
            ("Pending Sync", self.get_pending_sync_count(), "🔄", self.colors['warning']),
            ("Attendance Today", self.get_today_attendance(), "✅", self.colors['info'])
        ]
        
        for i, (label, value, icon, color) in enumerate(stats):
            card = tk.Frame(stats_frame, bg='white', relief=tk.RAISED, bd=1)
            card.grid(row=0, column=i, padx=10, pady=10, sticky='nsew')
            stats_frame.grid_columnconfigure(i, weight=1)
            
            tk.Label(card, text=icon, font=('Arial', 40), bg='white').pack(pady=10)
            tk.Label(card, text=str(value), font=('Arial', 24, 'bold'), bg='white', fg=color).pack()
            tk.Label(card, text=label, font=('Arial', 12), bg='white').pack(pady=5)
        
        # Recent activity
        recent_frame = tk.LabelFrame(tab, text="Recent Activity", font=('Arial', 12, 'bold'))
        recent_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        self.recent_tree = ttk.Treeview(recent_frame, columns=('Date', 'Activity', 'Details'), show='headings', height=10)
        self.recent_tree.heading('Date', text='Date')
        self.recent_tree.heading('Activity', text='Activity')
        self.recent_tree.heading('Details', text='Details')
        self.recent_tree.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Load recent sync logs
        self.load_recent_activity()
    
    def create_student_tab(self):
        """Student management tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="📚 Students")
        
        # Left panel - Form
        form_frame = tk.LabelFrame(tab, text="Student Information", font=('Arial', 10, 'bold'))
        form_frame.pack(side=tk.LEFT, fill='y', padx=10, pady=10)
        
        # Form fields
        fields = [
            ('Admission No:', 'admission_no', 0),
            ('First Name:', 'first_name', 1),
            ('Last Name:', 'last_name', 2),
            ('Class:', 'class_name', 3),
            ('Section:', 'section', 4),
            ('Roll Number:', 'roll_number', 5),
            ('Date of Birth:', 'dob', 6),
            ('Gender:', 'gender', 7),
            ("Parent's Phone:", 'parent_phone', 8),
            ("Parent's Email:", 'parent_email', 9),
            ('Father Name:', 'father_name', 10),
            ('Mother Name:', 'mother_name', 11),
            ('Address:', 'address', 12)
        ]
        
        self.student_entries = {}
        
        for label, key, row in fields:
            tk.Label(form_frame, text=label).grid(row=row, column=0, sticky='e', padx=5, pady=5)
            
            if key == 'gender':
                entry = ttk.Combobox(form_frame, values=['Male', 'Female', 'Other'], width=25)
            elif key == 'address':
                entry = tk.Text(form_frame, height=3, width=27)
            else:
                entry = ttk.Entry(form_frame, width=27)
            
            entry.grid(row=row, column=1, padx=5, pady=5)
            self.student_entries[key] = entry
        
        # Buttons
        btn_frame = tk.Frame(form_frame)
        btn_frame.grid(row=13, column=0, columnspan=2, pady=10)
        
        tk.Button(btn_frame, text="➕ Add Student", command=self.add_student,
                 bg=self.colors['success'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="✏️ Update", command=self.update_student,
                 bg=self.colors['primary'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="🗑️ Delete", command=self.delete_student,
                 bg=self.colors['danger'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text="🔄 Clear", command=self.clear_student_form,
                 bg=self.colors['dark'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        
        # Right panel - Student list
        list_frame = tk.LabelFrame(tab, text="Student List", font=('Arial', 10, 'bold'))
        list_frame.pack(side=tk.RIGHT, fill='both', expand=True, padx=10, pady=10)
        
        # Search frame
        search_frame = tk.Frame(list_frame)
        search_frame.pack(fill='x', padx=10, pady=10)
        
        tk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=5)
        self.search_var = tk.StringVar()
        self.search_var.trace('w', lambda *args: self.search_students())
        search_entry = ttk.Entry(search_frame, textvariable=self.search_var, width=30)
        search_entry.pack(side=tk.LEFT, padx=5)
        
        tk.Label(search_frame, text="Class:").pack(side=tk.LEFT, padx=5)
        self.filter_class = ttk.Combobox(search_frame, values=self.get_class_list(), width=15)
        self.filter_class.bind('<<ComboboxSelected>>', lambda e: self.search_students())
        self.filter_class.pack(side=tk.LEFT, padx=5)
        
        # Treeview
        columns = ('ID', 'Admission No', 'Name', 'Class', 'Section', 'Parent Phone')
        self.student_tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=20)
        
        for col in columns:
            self.student_tree.heading(col, text=col)
            self.student_tree.column(col, width=120)
        
        scrollbar = ttk.Scrollbar(list_frame, orient='vertical', command=self.student_tree.yview)
        self.student_tree.configure(yscrollcommand=scrollbar.set)
        
        self.student_tree.pack(side=tk.LEFT, fill='both', expand=True, padx=10, pady=10)
        scrollbar.pack(side=tk.RIGHT, fill='y')
        
        self.student_tree.bind('<<TreeviewSelect>>', self.on_student_select)
        
        # Load students
        self.load_students()
    
    def create_attendance_tab(self):
        """Attendance marking tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="✅ Attendance")
        
        # Control panel
        control_frame = tk.Frame(tab)
        control_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(control_frame, text="Date:").pack(side=tk.LEFT, padx=5)
        self.attendance_date = tk.StringVar(value=datetime.now().strftime('%Y-%m-%d'))
        date_entry = ttk.Entry(control_frame, textvariable=self.attendance_date, width=15)
        date_entry.pack(side=tk.LEFT, padx=5)
        
        tk.Label(control_frame, text="Class:").pack(side=tk.LEFT, padx=5)
        self.attendance_class = ttk.Combobox(control_frame, values=self.get_class_list(), width=15)
        self.attendance_class.pack(side=tk.LEFT, padx=5)
        
        tk.Button(control_frame, text="Load Students", command=self.load_attendance_students,
                 bg=self.colors['primary'], fg='white', padx=20).pack(side=tk.LEFT, padx=10)
        tk.Button(control_frame, text="Save Attendance", command=self.save_attendance,
                 bg=self.colors['success'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        
        # Attendance canvas with scrollbar
        canvas_frame = tk.Frame(tab)
        canvas_frame.pack(fill='both', expand=True, padx=20, pady=10)
        
        canvas = tk.Canvas(canvas_frame)
        scrollbar = ttk.Scrollbar(canvas_frame, orient='vertical', command=canvas.yview)
        self.attendance_inner_frame = tk.Frame(canvas)
        
        self.attendance_inner_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.attendance_inner_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        self.attendance_widgets = []
    
    def create_results_tab(self):
        """Results management with colors"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="📊 Results")
        
        # Control panel
        control_frame = tk.Frame(tab)
        control_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(control_frame, text="Exam:").pack(side=tk.LEFT, padx=5)
        self.exam_combo = ttk.Combobox(control_frame, values=self.get_exam_list(), width=20)
        self.exam_combo.pack(side=tk.LEFT, padx=5)
        
        tk.Button(control_frame, text="Load Results", command=self.load_results,
                 bg=self.colors['primary'], fg='white', padx=20).pack(side=tk.LEFT, padx=10)
        tk.Button(control_frame, text="Add Exam", command=self.add_exam_dialog,
                 bg=self.colors['info'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        tk.Button(control_frame, text="Enter Results", command=self.enter_results_dialog,
                 bg=self.colors['success'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        
        # Results treeview with colors
        self.results_tree = ttk.Treeview(tab, columns=('Position', 'Name', 'Marks', 'Percentage', 'Grade'), 
                                         show='headings', height=15)
        
        for col in self.results_tree['columns']:
            self.results_tree.heading(col, text=col)
            self.results_tree.column(col, width=150)
        
        # Configure tags for colors
        self.results_tree.tag_configure('pos1', background='#FFD700')
        self.results_tree.tag_configure('pos2', background='#C0C0C0')
        self.results_tree.tag_configure('pos3', background='#CD7F32')
        self.results_tree.tag_configure('grade_A+', background='#00C853', foreground='white')
        self.results_tree.tag_configure('grade_A', background='#00E676', foreground='white')
        self.results_tree.tag_configure('grade_B', background='#FFEB3B', foreground='black')
        self.results_tree.tag_configure('grade_C', background='#FF9800', foreground='white')
        self.results_tree.tag_configure('grade_D', background='#FF5722', foreground='white')
        self.results_tree.tag_configure('grade_F', background='#D32F2F', foreground='white')
        
        scrollbar = ttk.Scrollbar(tab, orient='vertical', command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=scrollbar.set)
        
        self.results_tree.pack(side=tk.LEFT, fill='both', expand=True, padx=20, pady=10)
        scrollbar.pack(side=tk.RIGHT, fill='y', padx=(0, 20))
    
    def create_timetable_tab(self):
        """Timetable display tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="📅 Timetable")
        
        control_frame = tk.Frame(tab)
        control_frame.pack(fill='x', padx=20, pady=20)
        
        tk.Label(control_frame, text="Class:").pack(side=tk.LEFT, padx=5)
        self.timetable_class = ttk.Combobox(control_frame, values=self.get_class_list(), width=15)
        self.timetable_class.pack(side=tk.LEFT, padx=5)
        
        tk.Button(control_frame, text="View Timetable", command=self.view_timetable,
                 bg=self.colors['primary'], fg='white', padx=20).pack(side=tk.LEFT, padx=10)
        tk.Button(control_frame, text="Generate Auto", command=self.generate_timetable,
                 bg=self.colors['success'], fg='white', padx=20).pack(side=tk.LEFT, padx=5)
        
        # Timetable frame
        self.timetable_frame = tk.Frame(tab, bg='white')
        self.timetable_frame.pack(fill='both', expand=True, padx=20, pady=10)
    
    def create_reports_tab(self):
        """Reports generation tab"""
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="📄 Reports")
        
        # Export options
        export_frame = tk.LabelFrame(tab, text="Export Data", font=('Arial', 10, 'bold'))
        export_frame.pack(fill='x', padx=20, pady=10)
        
        tk.Button(export_frame, text="📊 Export Students to Excel", command=self.export_students_excel,
                 bg=self.colors['info'], fg='white', padx=20, pady=10).pack(pady=10)
        tk.Button(export_frame, text="📈 Export Attendance Report", command=self.export_attendance_report,
                 bg=self.colors['info'], fg='white', padx=20, pady=10).pack(pady=10)
        tk.Button(export_frame, text="📉 Export Results Report", command=self.export_results_report,
                 bg=self.colors['info'], fg='white', padx=20, pady=10).pack(pady=10)
        tk.Button(export_frame, text="💾 Backup Database", command=self.backup_database,
                 bg=self.colors['success'], fg='white', padx=20, pady=10).pack(pady=10)
        
        # Sync panel
        sync_frame = tk.LabelFrame(tab, text="Cloud Sync", font=('Arial', 10, 'bold'))
        sync_frame.pack(fill='x', padx=20, pady=10)
        
        self.sync_info_label = tk.Label(sync_frame, text="Not configured", font=('Arial', 10))
        self.sync_info_label.pack(pady=10)
        
        tk.Button(sync_frame, text="🌐 Configure Server", command=self.configure_server,
                 bg=self.colors['primary'], fg='white', padx=20, pady=10).pack(pady=5)
        tk.Button(sync_frame, text="🔄 Sync Now", command=self.sync_now,
                 bg=self.colors['success'], fg='white', padx=20, pady=10).pack(pady=5)
    
    # ========== Helper Methods ==========
    
    def get_class_list(self):
        """Get unique class names"""
        students = self.db.get_students()
        if students:
            return sorted(list(set([s['class_name'] for s in students if s['class_name']])))
        return []
    
    def get_exam_list(self):
        """Get exam names for dropdown"""
        exams = self.db.execute_query("SELECT id, exam_name FROM exams", fetch_all=True)
        if exams:
            return [f"{e['id']} - {e['exam_name']}" for e in exams]
        return []
    
    def get_pending_sync_count(self):
        """Count unsynced records"""
        students = len(self.db.get_unsynced_records('students') or [])
        attendance = len(self.db.get_unsynced_records('attendance') or [])
        results = len(self.db.get_unsynced_records('exam_results') or [])
        return students + attendance + results
    
    def get_today_attendance(self):
        """Get today's attendance count"""
        attendance = self.db.get_attendance(None, datetime.now().strftime('%Y-%m-%d'))
        if attendance:
            return len([a for a in attendance if a['status'] == 'present'])
        return 0
    
    def load_recent_activity(self):
        """Load recent sync activity into dashboard"""
        # Clear existing
        for item in self.recent_tree.get_children():
            self.recent_tree.delete(item)
        
        logs = self.db.execute_query(
            "SELECT * FROM sync_log ORDER BY id DESC LIMIT 10",
            fetch_all=True
        )
        
        if logs:
            for log in logs:
                status_icon = "✅" if log['status'] == 'success' else "❌"
                self.recent_tree.insert('', 0, values=(
                    log['sync_date'][:19],
                    f"{status_icon} Sync {log['table_name']}",
                    f"{log['records_synced']} records"
                ))
    
    def update_connection_status(self):
        """Update connection status in status bar"""
        is_connected = self.sync_manager.test_connection()
        if is_connected:
            self.connection_status.config(text="● Online", fg='green')
        else:
            self.connection_status.config(text="● Offline", fg='red')
        
        # Schedule next check
        self.root.after(30000, self.update_connection_status)  # Check every 30 seconds
    
    def start_auto_sync(self):
        """Start automatic sync every hour"""
        def auto_sync():
            if self.sync_manager.test_connection():
                self.sync_now(background=True)
            self.root.after(3600000, auto_sync)  # 1 hour
        
        self.root.after(3600000, auto_sync)
    
    # ========== Student Operations ==========
    
    def load_students(self):
        """Load students into treeview"""
        for item in self.student_tree.get_children():
            self.student_tree.delete(item)
        
        students = self.db.get_students()
        if students:
            for student in students:
                self.student_tree.insert('', 'end', values=(
                    student['id'],
                    student['admission_number'],
                    f"{student['first_name']} {student['last_name']}",
                    student['class_name'],
                    student['section'],
                    student['parent_phone']
                ))
    
    def search_students(self):
        """Search students by name or admission number"""
        search_term = self.search_var.get()
        class_filter = self.filter_class.get()
        
        for item in self.student_tree.get_children():
            self.student_tree.delete(item)
        
        students = self.db.get_students(class_filter if class_filter else None, search_term)
        if students:
            for student in students:
                self.student_tree.insert('', 'end', values=(
                    student['id'],
                    student['admission_number'],
                    f"{student['first_name']} {student['last_name']}",
                    student['class_name'],
                    student['section'],
                    student['parent_phone']
                ))
    
    def on_student_select(self, event):
        """Handle student selection"""
        selection = self.student_tree.selection()
        if selection:
            values = self.student_tree.item(selection[0])['values']
            student_id = values[0]
            
            # Get full student data
            student = self.db.execute_query(
                "SELECT * FROM students WHERE id = ?",
                (student_id,),
                fetch_one=True
            )
            
            if student:
                self.student_entries['admission_no'].delete(0, tk.END)
                self.student_entries['admission_no'].insert(0, student['admission_number'] or '')
                
                self.student_entries['first_name'].delete(0, tk.END)
                self.student_entries['first_name'].insert(0, student['first_name'] or '')
                
                self.student_entries['last_name'].delete(0, tk.END)
                self.student_entries['last_name'].insert(0, student['last_name'] or '')
                
                self.student_entries['class_name'].delete(0, tk.END)
                self.student_entries['class_name'].insert(0, student['class_name'] or '')
                
                self.student_entries['section'].delete(0, tk.END)
                self.student_entries['section'].insert(0, student['section'] or '')
                
                self.student_entries['roll_number'].delete(0, tk.END)
                self.student_entries['roll_number'].insert(0, student['roll_number'] or '')
                
                self.student_entries['dob'].delete(0, tk.END)
                self.student_entries['dob'].insert(0, student['date_of_birth'] or '')
                
                self.student_entries['gender'].set(student['gender'] or '')
                
                self.student_entries['parent_phone'].delete(0, tk.END)
                self.student_entries['parent_phone'].insert(0, student['parent_phone'] or '')
                
                self.student_entries['parent_email'].delete(0, tk.END)
                self.student_entries['parent_email'].insert(0, student['parent_email'] or '')
                
                self.student_entries['father_name'].delete(0, tk.END)
                self.student_entries['father_name'].insert(0, student['father_name'] or '')
                
                self.student_entries['mother_name'].delete(0, tk.END)
                self.student_entries['mother_name'].insert(0, student['mother_name'] or '')
                
                if 'address' in self.student_entries:
                    self.student_entries['address'].delete('1.0', tk.END)
                    self.student_entries['address'].insert('1.0', student['address'] or '')
    
    def add_student(self):
        """Add new student"""
        try:
            student_data = {
                'admission_number': self.student_entries['admission_no'].get(),
                'first_name': self.student_entries['first_name'].get(),
                'last_name': self.student_entries['last_name'].get(),
                'class_name': self.student_entries['class_name'].get(),
                'section': self.student_entries['section'].get(),
                'roll_number': self.student_entries['roll_number'].get(),
                'date_of_birth': self.student_entries['dob'].get(),
                'gender': self.student_entries['gender'].get(),
                'parent_phone': self.student_entries['parent_phone'].get(),
                'parent_email': self.student_entries['parent_email'].get(),
                'father_name': self.student_entries['father_name'].get(),
                'mother_name': self.student_entries['mother_name'].get(),
                'address': self.student_entries['address'].get('1.0', tk.END).strip() if 'address' in self.student_entries else ''
            }
            
            # Validation
            if not student_data['first_name'] or not student_data['last_name']:
                messagebox.showerror("Error", "Name is required!")
                return
            
            if not student_data['parent_phone']:
                messagebox.showerror("Error", "Parent phone is required!")
                return
            
            self.db.add_student(student_data)
            messagebox.showinfo("Success", "Student added successfully!")
            self.clear_student_form()
            self.load_students()
            self.update_dashboard_stats()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to add student: {str(e)}")
    
    def update_student(self):
        """Update selected student"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a student to update")
            return
        
        try:
            student_id = self.student_tree.item(selection[0])['values'][0]
            
            student_data = {
                'first_name': self.student_entries['first_name'].get(),
                'last_name': self.student_entries['last_name'].get(),
                'class_name': self.student_entries['class_name'].get(),
                'section': self.student_entries['section'].get(),
                'roll_number': self.student_entries['roll_number'].get(),
                'date_of_birth': self.student_entries['dob'].get(),
                'gender': self.student_entries['gender'].get(),
                'parent_phone': self.student_entries['parent_phone'].get(),
                'parent_email': self.student_entries['parent_email'].get(),
                'father_name': self.student_entries['father_name'].get(),
                'mother_name': self.student_entries['mother_name'].get(),
                'address': self.student_entries['address'].get('1.0', tk.END).strip() if 'address' in self.student_entries else ''
            }
            
            self.db.update_student(student_id, student_data)
            messagebox.showinfo("Success", "Student updated successfully!")
            self.load_students()
            self.update_dashboard_stats()
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to update: {str(e)}")
    
    def delete_student(self):
        """Delete selected student"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a student to delete")
            return
        
        if messagebox.askyesno("Confirm", "Are you sure you want to delete this student?"):
            student_id = self.student_tree.item(selection[0])['values'][0]
            self.db.delete_student(student_id)
            messagebox.showinfo("Success", "Student deleted successfully!")
            self.clear_student_form()
            self.load_students()
            self.update_dashboard_stats()
    
    def clear_student_form(self):
        """Clear all student form fields"""
        for key, entry in self.student_entries.items():
            if key == 'address':
                entry.delete('1.0', tk.END)
            elif key == 'gender':
                entry.set('')
            else:
                entry.delete(0, tk.END)
    
    # ========== Attendance Operations ==========
    
    def load_attendance_students(self):
        """Load students for attendance marking"""
        class_name = self.attendance_class.get()
        date_str = self.attendance_date.get()
        
        if not class_name:
            messagebox.showwarning("Warning", "Please select a class")
            return
        
        # Clear previous widgets
        for widget in self.attendance_widgets:
            widget.destroy()
        self.attendance_widgets.clear()
        
        # Get students
        attendance_data = self.db.get_attendance(class_name, date_str)
        
        if attendance_data:
            # Create header
            header = tk.Frame(self.attendance_inner_frame, bg=self.colors['primary'], height=40)
            header.pack(fill='x', pady=(0, 10))
            header.pack_propagate(False)
            
            tk.Label(header, text="Student Name", font=('Arial', 10, 'bold'), 
                    bg=self.colors['primary'], fg='white', width=30).pack(side=tk.LEFT, padx=10)
            tk.Label(header, text="Status", font=('Arial', 10, 'bold'),
                    bg=self.colors['primary'], fg='white', width=30).pack(side=tk.LEFT, padx=10)
            tk.Label(header, text="Remarks", font=('Arial', 10, 'bold'),
                    bg=self.colors['primary'], fg='white', width=30).pack(side=tk.LEFT, padx=10)
            
            self.attendance_widgets.append(header)
            
            # Create rows for each student
            for student in attendance_data:
                row_frame = tk.Frame(self.attendance_inner_frame, bg='white', relief=tk.RIDGE, bd=1)
                row_frame.pack(fill='x', pady=2)
                
                # Student name
                name_label = tk.Label(row_frame, text=f"{student['first_name']} {student['last_name']}",
                                     bg='white', width=30, anchor='w')
                name_label.pack(side=tk.LEFT, padx=10)
                
                # Status buttons
                status_var = tk.StringVar(value=student['status'] if student['status'] else 'present')
                
                present_btn = tk.Radiobutton(row_frame, text="✓ Present", variable=status_var,
                                            value="present", bg='white', 
                                            selectcolor=self.colors['success'])
                present_btn.pack(side=tk.LEFT, padx=5)
                
                absent_btn = tk.Radiobutton(row_frame, text="✗ Absent", variable=status_var,
                                           value="absent", bg='white',
                                           selectcolor=self.colors['danger'])
                absent_btn.pack(side=tk.LEFT, padx=5)
                
                late_btn = tk.Radiobutton(row_frame, text="⏰ Late", variable=status_var,
                                         value="late", bg='white',
                                         selectcolor=self.colors['warning'])
                late_btn.pack(side=tk.LEFT, padx=5)
                
                # Remarks entry
                remarks_entry = tk.Entry(row_frame, width=30)
                if student['remarks']:
                    remarks_entry.insert(0, student['remarks'])
                remarks_entry.pack(side=tk.LEFT, padx=10)
                
                # Store widgets for saving
                self.attendance_widgets.append({
                    'row_frame': row_frame,
                    'student_id': student['id'],
                    'status_var': status_var,
                    'remarks': remarks_entry
                })
        else:
            tk.Label(self.attendance_inner_frame, text="No students found in this class",
                    font=('Arial', 12), fg='gray').pack(pady=50)
    
    def save_attendance(self):
        """Save attendance records"""
        if not self.attendance_widgets:
            messagebox.showwarning("Warning", "No attendance data to save")
            return
        
        saved_count = 0
        for widget in self.attendance_widgets:
            if isinstance(widget, dict):
                attendance_data = {
                    'student_id': widget['student_id'],
                    'date': self.attendance_date.get(),
                    'status': widget['status_var'].get(),
                    'remarks': widget['remarks'].get()
                }
                self.db.save_attendance(attendance_data)
                saved_count += 1
        
        messagebox.showinfo("Success", f"Attendance saved for {saved_count} students!")
        self.sync_status.config(text="⚠️ Pending sync", fg='orange')
        self.update_dashboard_stats()
    
    # ========== Results Operations ==========
    
    def add_exam_dialog(self):
        """Dialog to add new exam"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add New Exam")
        dialog.geometry("400x500")
        dialog.transient(self.root)
        dialog.grab_set()
        
        fields = {}
        labels = [
            ('Exam Name:', 'exam_name'),
            ('Exam Type:', 'exam_type'),
            ('Class:', 'class_name'),
            ('Subject:', 'subject_name'),
            ('Total Marks:', 'total_marks'),
            ('Passing Marks:', 'passing_marks'),
            ('Exam Date:', 'exam_date')
        ]
        
        for i, (label, key) in enumerate(labels):
            tk.Label(dialog, text=label).grid(row=i, column=0, padx=10, pady=5, sticky='e')
            
            if key == 'exam_type':
                entry = ttk.Combobox(dialog, values=['Mid-Term', 'Final Exam', 'Test', 'Quiz'], width=25)
            elif key == 'class_name':
                entry = ttk.Combobox(dialog, values=self.get_class_list(), width=25)
            else:
                entry = ttk.Entry(dialog, width=27)
            
            entry.grid(row=i, column=1, padx=10, pady=5)
            fields[key] = entry
        
        def save_exam():
            exam_data = {
                'exam_name': fields['exam_name'].get(),
                'exam_type': fields['exam_type'].get(),
                'class_name': fields['class_name'].get(),
                'subject_name': fields['subject_name'].get(),
                'total_marks': int(fields['total_marks'].get()),
                'passing_marks': int(fields['passing_marks'].get()),
                'exam_date': fields['exam_date'].get()
            }
            
            self.db.add_exam(exam_data)
            messagebox.showinfo("Success", "Exam added successfully!")
            dialog.destroy()
            
            # Refresh exam list
            self.exam_combo['values'] = self.get_exam_list()
        
        tk.Button(dialog, text="Save Exam", command=save_exam,
                 bg=self.colors['success'], fg='white', padx=20).grid(row=len(labels), column=0, columnspan=2, pady=20)
    
    def enter_results_dialog(self):
        """Dialog to enter exam results"""
        exam_selection = self.exam_combo.get()
        if not exam_selection:
            messagebox.showwarning("Warning", "Please select an exam first")
            return
        
        exam_id = int(exam_selection.split(' - ')[0])
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Enter Exam Results")
        dialog.geometry("600x500")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Get students for this exam's class
        exam = self.db.execute_query("SELECT * FROM exams WHERE id = ?", (exam_id,), fetch_one=True)
        if not exam:
            messagebox.showerror("Error", "Exam not found")
            dialog.destroy()
            return
        
        students = self.db.get_students(exam['class_name'])
        
        # Create scrollable frame
        canvas = tk.Canvas(dialog)
        scrollbar = ttk.Scrollbar(dialog, orient='vertical', command=canvas.yview)
        scrollable_frame = tk.Frame(canvas)
        
        scrollable_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Header
        tk.Label(scrollable_frame, text=f"Entering results for: {exam['exam_name']}",
                font=('Arial', 12, 'bold')).pack(pady=10)
        tk.Label(scrollable_frame, text=f"Class: {exam['class_name']} | Total Marks: {exam['total_marks']}",
                font=('Arial', 10)).pack(pady=5)
        
        # Results entries
        result_entries = {}
        for student in students:
            frame = tk.Frame(scrollable_frame, relief=tk.RIDGE, bd=1)
            frame.pack(fill='x', padx=10, pady=5)
            
            tk.Label(frame, text=f"{student['first_name']} {student['last_name']}",
                    width=30, anchor='w').pack(side=tk.LEFT, padx=10)
            
            marks_entry = tk.Entry(frame, width=15)
            marks_entry.pack(side=tk.LEFT, padx=10)
            tk.Label(frame, text=f"/ {exam['total_marks']}").pack(side=tk.LEFT)
            
            result_entries[student['id']] = marks_entry
        
        def save_all_results():
            results_data = []
            for student_id, marks_entry in result_entries.items():
                marks_str = marks_entry.get()
                if marks_str:
                    marks = float(marks_str)
                    percentage = (marks / exam['total_marks']) * 100
                    grade, _ = self.db.calculate_grade(percentage)
                    
                    results_data.append({
                        'student_id': student_id,
                        'exam_id': exam_id,
                        'marks_obtained': marks,
                        'percentage': percentage,
                        'grade': grade
                    })
            
            if results_data:
                self.db.save_results(results_data)
                messagebox.showinfo("Success", f"Results saved for {len(results_data)} students!")
                dialog.destroy()
                self.load_results()
        
        tk.Button(dialog, text="Save All Results", command=save_all_results,
                 bg=self.colors['success'], fg='white', padx=30, pady=10).pack(pady=10)
    
    def load_results(self):
        """Load and display results with rankings"""
        exam_selection = self.exam_combo.get()
        if not exam_selection:
            return
        
        exam_id = int(exam_selection.split(' - ')[0])
        
        # Clear existing
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        
        # Get results with ranking
        results = list(self.db.get_results_with_ranking(exam_id))
        
        for result in results:
            # Determine position tag
            if result['position'] == 1:
                pos_tag = 'pos1'
            elif result['position'] == 2:
                pos_tag = 'pos2'
            elif result['position'] == 3:
                pos_tag = 'pos3'
            else:
                pos_tag = ''
            
            # Determine grade tag
            grade_clean = result['grade'].replace('+', '_plus')
            grade_tag = f'grade_{grade_clean}'
            
            # Insert with tags
            item_id = self.results_tree.insert('', 'end', values=(
                f"{result['position']}{self.get_position_emoji(result['position'])}",
                f"{result['first_name']} {result['last_name']}",
                f"{result['marks_obtained']}/{result['total_marks']}",
                f"{result['percentage']:.1f}%",
                result['grade']
            ))
            
            # Apply tags
            if pos_tag:
                self.results_tree.item(item_id, tags=(pos_tag, grade_tag))
            else:
                self.results_tree.item(item_id, tags=(grade_tag,))
    
    def get_position_emoji(self, position):
        if position == 1:
            return " 🥇"
        elif position == 2:
            return " 🥈"
        elif position == 3:
            return " 🥉"
        return ""
    
    # ========== Timetable Operations ==========
    
    def view_timetable(self):
        """Display timetable for selected class"""
        class_name = self.timetable_class.get()
        if not class_name:
            messagebox.showwarning("Warning", "Please select a class")
            return
        
        # Clear previous timetable
        for widget in self.timetable_frame.winfo_children():
            widget.destroy()
        
        # Create timetable grid
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        periods = range(1, 7)
        
        # Create header
        header_frame = tk.Frame(self.timetable_frame, bg=self.colors['primary'])
        header_frame.pack(fill='x')
        
        tk.Label(header_frame, text="Time/Period", width=15, bg=self.colors['primary'],
                fg='white', font=('Arial', 10, 'bold')).pack(side=tk.LEFT, padx=2, pady=5)
        
        for period in periods:
            tk.Label(header_frame, text=f"Period {period}", width=12, bg=self.colors['primary'],
                    fg='white', font=('Arial', 10, 'bold')).pack(side=tk.LEFT, padx=2, pady=5)
        
        # Get timetable data from database
        timetable_data = self.db.execute_query(
            "SELECT * FROM timetable WHERE class_name = ? ORDER BY day, period_number",
            (class_name,),
            fetch_all=True
        )
        
        # Create timetable dict
        timetable_dict = {}
        if timetable_data:
            for entry in timetable_data:
                key = (entry['day'], entry['period_number'])
                timetable_dict[key] = entry
        
        # Create rows for each day
        for day in days:
            row_frame = tk.Frame(self.timetable_frame)
            row_frame.pack(fill='x', pady=1)
            
            # Day label
            tk.Label(row_frame, text=day, width=15, bg='#f0f0f0',
                    relief=tk.RIDGE, font=('Arial', 9, 'bold')).pack(side=tk.LEFT, padx=2, fill='both', expand=True)
            
            # Period cells
            for period in periods:
                entry = timetable_dict.get((day, period))
                if entry:
                    text = f"{entry['subject_name']}\n{entry['teacher_name']}"
                    bg_color = '#e8f5e9'
                else:
                    text = "Free"
                    bg_color = '#fff3e0'
                
                cell = tk.Label(row_frame, text=text, width=12, bg=bg_color,
                               relief=tk.RIDGE, font=('Arial', 8))
                cell.pack(side=tk.LEFT, padx=2, fill='both', expand=True)
    
    def generate_timetable(self):
        """Auto-generate timetable based on subjects and teachers"""
        class_name = self.timetable_class.get()
        if not class_name:
            messagebox.showwarning("Warning", "Please select a class")
            return
        
        if messagebox.askyesno("Confirm", "This will generate a new timetable. Continue?"):
            # Call server API to auto-generate
            if self.sync_manager.test_connection():
                try:
                    response = requests.post(
                        f"{self.sync_manager.server_url}/api/timetable/auto_generate/",
                        headers={'Authorization': f'Bearer {self.sync_manager.token}'},
                        json={'class_name': class_name, 'academic_year': '2024'},
                        timeout=30
                    )
                    
                    if response.status_code == 200:
                        messagebox.showinfo("Success", "Timetable generated successfully!")
                        self.view_timetable()
                    else:
                        messagebox.showerror("Error", "Failed to generate timetable")
                except:
                    messagebox.showerror("Error", "Server connection failed")
            else:
                messagebox.showerror("Error", "Cannot generate offline. Please connect to server.")
    
    # ========== Sync Operations ==========
    
    def configure_server(self):
        """Configure server connection settings"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Configure Cloud Sync")
        dialog.geometry("450x350")
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="Server Configuration", font=('Arial', 14, 'bold')).pack(pady=10)
        
        # Get current settings
        current_url = self.db.get_setting('server_url', '')
        current_username = self.db.get_setting('username', '')
        
        frame = tk.Frame(dialog)
        frame.pack(pady=20)
        
        tk.Label(frame, text="Server URL:").grid(row=0, column=0, padx=10, pady=10, sticky='e')
        url_entry = ttk.Entry(frame, width=35)
        url_entry.insert(0, current_url or "https://yourusername.pythonanywhere.com")
        url_entry.grid(row=0, column=1, padx=10, pady=10)
        
        tk.Label(frame, text="Username:").grid(row=1, column=0, padx=10, pady=10, sticky='e')
        username_entry = ttk.Entry(frame, width=35)
        username_entry.insert(0, current_username)
        username_entry.grid(row=1, column=1, padx=10, pady=10)
        
        tk.Label(frame, text="Password:").grid(row=2, column=0, padx=10, pady=10, sticky='e')
        password_entry = ttk.Entry(frame, width=35, show="*")
        password_entry.grid(row=2, column=1, padx=10, pady=10)
        
        status_label = tk.Label(dialog, text="", fg='blue')
        status_label.pack(pady=10)
        
        def test_and_save():
            server_url = url_entry.get().rstrip('/')
            username = username_entry.get()
            password = password_entry.get()
            
            status_label.config(text="Testing connection...")
            dialog.update()
            
            success, message = self.sync_manager.set_server_config(server_url, username, password)
            
            if success:
                status_label.config(text=f"✅ {message}", fg='green')
                self.sync_info_label.config(text=f"Connected to: {server_url}")
                self.update_connection_status()
                messagebox.showinfo("Success", "Server configured successfully!")
                dialog.destroy()
            else:
                status_label.config(text=f"❌ {message}", fg='red')
        
        tk.Button(dialog, text="Test & Save", command=test_and_save,
                 bg=self.colors['success'], fg='white', padx=30, pady=10).pack(pady=20)
    
    def sync_now(self, background=False):
        """Perform synchronization with server"""
        if not self.sync_manager.server_url:
            messagebox.showwarning("Warning", "Please configure server first")
            self.configure_server()
            return
        
        if not background:
            messagebox.showinfo("Sync", "Starting synchronization...")
        
        # Update status
        self.sync_status.config(text="🔄 Syncing...", fg='blue')
        
        def sync_thread():
            try:
                # First, sync local data to server
                def progress_callback(msg):
                    self.sync_status.config(text=msg, fg='blue')
                    if not background:
                        self.status_label.config(text=msg)
                
                upload_result = self.sync_manager.sync_to_server(progress_callback)
                
                # Then, download latest data from server
                success, message = self.sync_manager.sync_from_server(progress_callback)
                
                if success:
                    self.sync_status.config(text="✅ Synced", fg='green')
                    if not background:
                        messagebox.showinfo("Success", f"Sync completed!\n\nUploaded:\n- Students: {upload_result['students']}\n- Attendance: {upload_result['attendance']}\n- Results: {upload_result['results']}")
                    
                    # Reload data
                    self.load_students()
                    self.update_dashboard_stats()
                    self.load_recent_activity()
                else:
                    self.sync_status.config(text="❌ Sync failed", fg='red')
                    if not background:
                        messagebox.showerror("Error", f"Sync failed: {message}")
                
                self.status_label.config(text="Ready")
                
            except Exception as e:
                self.sync_status.config(text="❌ Sync failed", fg='red')
                if not background:
                    messagebox.showerror("Error", f"Sync error: {str(e)}")
        
        # Run sync in background thread
        thread = threading.Thread(target=sync_thread)
        thread.daemon = True
        thread.start()
    
    def view_sync_log(self):
        """View synchronization history"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Sync Log")
        dialog.geometry("700x400")
        dialog.transient(self.root)
        
        tree = ttk.Treeview(dialog, columns=('Date', 'Table', 'Records', 'Status'), show='headings')
        tree.heading('Date', text='Date')
        tree.heading('Table', text='Table')
        tree.heading('Records', text='Records')
        tree.heading('Status', text='Status')
        tree.pack(fill='both', expand=True, padx=10, pady=10)
        
        logs = self.db.execute_query(
            "SELECT * FROM sync_log ORDER BY id DESC LIMIT 50",
            fetch_all=True
        )
        
        if logs:
            for log in logs:
                status = "✅ Success" if log['status'] == 'success' else f"❌ {log['status']}"
                tree.insert('', 'end', values=(
                    log['sync_date'][:19],
                    log['table_name'],
                    log['records_synced'],
                    status
                ))
    
    # ========== Report Operations ==========
    
    def export_students_excel(self):
        """Export students to Excel"""
        try:
            students = self.db.get_students()
            if not students:
                messagebox.showwarning("Warning", "No students to export")
                return
            
            # Convert to DataFrame
            data = []
            for student in students:
                data.append({
                    'Admission No': student['admission_number'],
                    'First Name': student['first_name'],
                    'Last Name': student['last_name'],
                    'Class': student['class_name'],
                    'Section': student['section'],
                    'Roll Number': student['roll_number'],
                    "Parent's Phone": student['parent_phone'],
                    "Parent's Email": student['parent_email'],
                    'Father Name': student['father_name'],
                    'Mother Name': student['mother_name']
                })
            
            df = pd.DataFrame(data)
            
            # Save file
            filename = f"students_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            df.to_excel(filename, index=False)
            
            messagebox.showinfo("Success", f"Exported to {filename}")
            
        except Exception as e:
            messagebox.showerror("Error", f"Export failed: {str(e)}")
    
    def export_attendance_report(self):
        """Export attendance report"""
        class_name = simpledialog.askstring("Class", "Enter class name:")
        if not class_name:
            return
        
        start_date = simpledialog.askstring("Start Date", "Enter start date (YYYY-MM-DD):")
        end_date = simpledialog.askstring("End Date", "Enter end date (YYYY-MM-DD):")
        
        if start_date and end_date:
            attendance = self.db.get_attendance_report(class_name, start_date, end_date)
            
            if attendance:
                data = []
                for record in attendance:
                    data.append({
                        'Student Name': f"{record['first_name']} {record['last_name']}",
                        'Date': record['date'],
                        'Status': record['status']
                    })
                
                df = pd.DataFrame(data)
                filename = f"attendance_{class_name}_{start_date}_to_{end_date}.xlsx"
                df.to_excel(filename, index=False)
                messagebox.showinfo("Success", f"Exported to {filename}")
            else:
                messagebox.showwarning("Warning", "No attendance data found")
    
    def export_results_report(self):
        """Export results report"""
        exam_selection = self.exam_combo.get()
        if not exam_selection:
            messagebox.showwarning("Warning", "Please select an exam")
            return
        
        exam_id = int(exam_selection.split(' - ')[0])
        results = list(self.db.get_results_with_ranking(exam_id))
        
        if results:
            data = []
            for result in results:
                data.append({
                    'Position': result['position'],
                    'Student Name': f"{result['first_name']} {result['last_name']}",
                    'Class': result['class_name'],
                    'Marks Obtained': result['marks_obtained'],
                    'Total Marks': result['total_marks'],
                    'Percentage': f"{result['percentage']:.1f}%",
                    'Grade': result['grade']
                })
            
            df = pd.DataFrame(data)
            filename = f"results_{exam_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            df.to_excel(filename, index=False)
            messagebox.showinfo("Success", f"Exported to {filename}")
        else:
            messagebox.showwarning("Warning", "No results found for this exam")
    
    def export_to_excel(self):
        """Generic Excel export"""
        self.export_students_excel()
    
    def export_to_pdf(self):
        """Export report to PDF"""
        if not REPORTLAB_AVAILABLE:
            messagebox.showerror("Error", "ReportLab not installed. Please install: pip install reportlab")
            return
        
        try:
            students = self.db.get_students()
            if not students:
                messagebox.showwarning("Warning", "No data to export")
                return
            
            filename = f"school_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
            doc = SimpleDocTemplate(filename, pagesize=letter)
            story = []
            
            # Title
            styles = getSampleStyleSheet()
            title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=24, textColor=colors.HexColor('#667eea'))
            title = Paragraph("Student Management System Report", title_style)
            story.append(title)
            story.append(Spacer(1, 20))
            
            # Date
            date_style = ParagraphStyle('DateStyle', parent=styles['Normal'])
            date_text = Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", date_style)
            story.append(date_text)
            story.append(Spacer(1, 20))
            
            # Student table
            table_data = [['Admission No', 'Name', 'Class', "Parent's Phone"]]
            for student in students:
                table_data.append([
                    student['admission_number'] or '',
                    f"{student['first_name']} {student['last_name']}",
                    student['class_name'] or '',
                    student['parent_phone'] or ''
                ])
            
            table = Table(table_data)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ]))
            
            story.append(table)
            doc.build(story)
            
            messagebox.showinfo("Success", f"PDF report saved as {filename}")
            
        except Exception as e:
            messagebox.showerror("Error", f"PDF generation failed: {str(e)}")
    
    def backup_database(self):
        """Backup local database"""
        try:
            import shutil
            backup_name = f"school_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            shutil.copy2('school_local.db', backup_name)
            messagebox.showinfo("Success", f"Database backed up as {backup_name}")
        except Exception as e:
            messagebox.showerror("Error", f"Backup failed: {str(e)}")
    
    def restore_database(self):
        """Restore database from backup"""
        filename = filedialog.askopenfilename(
            title="Select backup file",
            filetypes=[("Database files", "*.db"), ("All files", "*.*")]
        )
        
        if filename:
            if messagebox.askyesno("Confirm", "This will overwrite current data. Continue?"):
                try:
                    import shutil
                    shutil.copy2(filename, 'school_local.db')
                    messagebox.showinfo("Success", "Database restored. Please restart the application.")
                    self.root.quit()
                except Exception as e:
                    messagebox.showerror("Error", f"Restore failed: {str(e)}")
    
    def attendance_report(self):
        """Generate attendance report dialog"""
        self.export_attendance_report()
    
    def result_report(self):
        """Generate result report"""
        self.export_results_report()
    
    def class_performance_report(self):
        """Generate class performance report"""
        class_name = simpledialog.askstring("Class", "Enter class name:")
        if class_name:
            messagebox.showinfo("Info", "Feature coming soon!")
    
    def update_dashboard_stats(self):
        """Update dashboard statistics"""
        # This would refresh the dashboard if visible
        pass
    
    def show_manual(self):
        """Show user manual"""
        messagebox.showinfo("User Manual", 
            "Student Management System v2.0\n\n"
            "Features:\n"
            "• Add/Edit/Delete Students\n"
            "• Mark Attendance\n"
            "• Manage Exam Results with Color Coding\n"
            "• Generate Timetable\n"
            "• Export Reports to Excel/PDF\n"
            "• Cloud Sync with Django Backend\n\n"
            "For support, contact your system administrator.")
    
    def show_about(self):
        """Show about dialog"""
        messagebox.showinfo("About", 
            "Student Management System v2.0\n\n"
            "A comprehensive solution for managing\n"
            "students, attendance, and results.\n\n"
            "Features offline capability and cloud sync.\n\n"
            "© 2024 All Rights Reserved")

def main():
    root = tk.Tk()
    app = StudentManagementApp(root)
    
    # Set window icon (optional)
    try:
        root.iconbitmap('school.ico')
    except:
        pass
    
    root.mainloop()

if __name__ == "__main__":
    main()