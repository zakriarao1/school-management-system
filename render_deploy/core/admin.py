from django.contrib import admin
from django.utils.html import format_html
from .models import *

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['admission_number', 'full_name', 'class_name', 'roll_number', 'parent_phone', 'is_active']
    list_filter = ['class_name', 'section', 'is_active', 'gender']
    search_fields = ['admission_number', 'first_name', 'last_name', 'parent_phone']
    list_editable = ['roll_number', 'is_active']
    
    fieldsets = (
        ('Personal Information', {
            'fields': ('admission_number', 'first_name', 'last_name', 'date_of_birth', 'gender')
        }),
        ('Academic Information', {
            'fields': ('class_name', 'section', 'roll_number')
        }),
        ('Contact Information', {
            'fields': ('phone', 'email', 'address')
        }),
        ('Parent Information', {
            'fields': ('father_name', 'mother_name', 'parent_phone', 'parent_email')
        }),
    )
    
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"
    full_name.short_description = 'Name'

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):
    list_display = ['employee_id', 'full_name', 'qualification', 'specialization', 'phone', 'email']
    search_fields = ['employee_id', 'first_name', 'last_name', 'email']
    list_filter = ['qualification', 'is_active']

@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ['student', 'date', 'status', 'marked_by']
    list_filter = ['date', 'status', 'student__class_name']
    date_hierarchy = 'date'

class ExamResultInline(admin.TabularInline):
    model = ExamResult
    extra = 1
    fields = ['student', 'marks_obtained', 'percentage', 'grade']

@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ['exam_name', 'subject', 'class_name', 'exam_date', 'total_marks']
    list_filter = ['exam_type', 'class_name', 'subject']
    inlines = [ExamResultInline]

@admin.register(ExamResult)
class ExamResultAdmin(admin.ModelAdmin):
    list_display = ['student', 'exam', 'marks_obtained', 'percentage', 'colored_grade']
    list_filter = ['exam__subject', 'grade']
    
    def colored_grade(self, obj):
        colors = {
            'A+': '#00C853',
            'A': '#00E676',
            'B': '#FFEB3B',
            'C': '#FF9800',
            'D': '#FF5722',
            'E': '#F44336',
            'F': '#D32