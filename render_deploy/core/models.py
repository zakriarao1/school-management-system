from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from datetime import datetime

class Student(models.Model):
    GENDER_CHOICES = [
        ('M', 'Male'),
        ('F', 'Female'),
        ('O', 'Other'),
    ]
    
    admission_number = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES)
    class_name = models.CharField(max_length=20)  # e.g., "Class 10"
    section = models.CharField(max_length=10, blank=True)
    roll_number = models.IntegerField(null=True, blank=True)
    
    # Contact information
    phone = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    
    # Parent information
    father_name = models.CharField(max_length=100, blank=True)
    mother_name = models.CharField(max_length=100, blank=True)
    parent_phone = models.CharField(max_length=15)
    parent_email = models.EmailField(blank=True)
    
    # Metadata
    admission_date = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.admission_number})"
    
    def full_name(self):
        return f"{self.first_name} {self.last_name}"
    
    class Meta:
        ordering = ['class_name', 'roll_number', 'first_name']

class Teacher(models.Model):
    QUALIFICATION_CHOICES = [
        ('BA', 'Bachelor of Arts'),
        ('BSc', 'Bachelor of Science'),
        ('BEd', 'Bachelor of Education'),
        ('MA', 'Master of Arts'),
        ('MSc', 'Master of Science'),
        ('PhD', 'Doctor of Philosophy'),
    ]
    
    employee_id = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    qualification = models.CharField(max_length=100)
    specialization = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    email = models.EmailField(unique=True)
    hire_date = models.DateField()
    
    # User account link
    user = models.OneToOneField(User, on_delete=models.SET_NULL, null=True, blank=True)
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.employee_id})"
    
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

class Subject(models.Model):
    name = models.CharField(max_length=50)
    code = models.CharField(max_length=20, unique=True)
    class_name = models.CharField(max_length=20)  # Which class this subject belongs to
    teachers = models.ManyToManyField(Teacher, related_name='subjects')
    
    def __str__(self):
        return f"{self.name} ({self.code})"

class Attendance(models.Model):
    STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('late', 'Late'),
        ('excused', 'Excused'),
    ]
    
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    remarks = models.TextField(blank=True)
    marked_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    
    class Meta:
        unique_together = ['student', 'date']
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.student.full_name()} - {self.date} - {self.status}"

class TeacherAttendance(models.Model):
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE, related_name='attendances')
    date = models.DateField()
    status = models.CharField(max_length=10, choices=[('present', 'Present'), ('absent', 'Absent'), ('late', 'Late')])
    check_in_time = models.TimeField(null=True, blank=True)
    check_out_time = models.TimeField(null=True, blank=True)
    remarks = models.TextField(blank=True)
    
    class Meta:
        unique_together = ['teacher', 'date']

class Exam(models.Model):
    EXAM_TYPES = [
        ('mid_term', 'Mid Term Exam'),
        ('final', 'Final Exam'),
        ('test', 'Regular Test'),
        ('quiz', 'Quiz'),
    ]
    
    exam_name = models.CharField(max_length=100)
    exam_type = models.CharField(max_length=20, choices=EXAM_TYPES)
    class_name = models.CharField(max_length=20)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    exam_date = models.DateField()
    total_marks = models.IntegerField()
    passing_marks = models.IntegerField()
    academic_year = models.CharField(max_length=20)
    
    def __str__(self):
        return f"{self.exam_name} - {self.subject.name} - {self.class_name}"

class ExamResult(models.Model):
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='results')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='exam_results')
    marks_obtained = models.FloatField(validators=[MinValueValidator(0)])
    
    # Auto-calculated fields
    percentage = models.FloatField(editable=False, null=True)
    grade = models.CharField(max_length=2, editable=False, null=True)
    remarks = models.TextField(blank=True)
    
    def save(self, *args, **kwargs):
        # Calculate percentage
        if self.marks_obtained and self.exam.total_marks:
            self.percentage = (self.marks_obtained / self.exam.total_marks) * 100
            
            # Calculate grade
            if self.percentage >= 90:
                self.grade = 'A+'
            elif self.percentage >= 80:
                self.grade = 'A'
            elif self.percentage >= 70:
                self.grade = 'B'
            elif self.percentage >= 60:
                self.grade = 'C'
            elif self.percentage >= 50:
                self.grade = 'D'
            elif self.percentage >= 40:
                self.grade = 'E'
            else:
                self.grade = 'F'
        
        super().save(*args, **kwargs)
    
    class Meta:
        unique_together = ['exam', 'student']
    
    def __str__(self):
        return f"{self.student.full_name()} - {self.exam.exam_name}: {self.marks_obtained}"

class Timetable(models.Model):
    DAYS_OF_WEEK = [
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
    ]
    
    class_name = models.CharField(max_length=20)
    day = models.CharField(max_length=10, choices=DAYS_OF_WEEK)
    period_number = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(8)])
    start_time = models.TimeField()
    end_time = models.TimeField()
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    teacher = models.ForeignKey(Teacher, on_delete=models.CASCADE)
    room_number = models.CharField(max_length=20, blank=True)
    
    class Meta:
        unique_together = ['class_name', 'day', 'period_number']
        ordering = ['class_name', 'day', 'period_number']
    
    def __str__(self):
        return f"{self.class_name} - {self.day} Period {self.period_number}: {self.subject.name}"

class SyncLog(models.Model):
    """Track sync status between desktop and server"""
    device_id = models.CharField(max_length=100)
    last_sync = models.DateTimeField(auto_now=True)
    records_synced = models.IntegerField(default=0)
    status = models.CharField(max_length=20, default='success')
    
    def __str__(self):
        return f"{self.device_id} - {self.last_sync}"