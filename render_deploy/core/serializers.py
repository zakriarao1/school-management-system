from rest_framework import serializers
from .models import (
    Student, Teacher, Subject, Attendance, 
    TeacherAttendance, Exam, ExamResult, Timetable
)

class StudentSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = Student
        fields = '__all__'
    
    def get_full_name(self, obj):
        return obj.full_name()

class TeacherSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    
    class Meta:
        model = Teacher
        fields = '__all__'
    
    def get_full_name(self, obj):
        return obj.full_name()

class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = '__all__'

class AttendanceSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.full_name', read_only=True)
    
    class Meta:
        model = Attendance
        fields = '__all__'

class ExamSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    
    class Meta:
        model = Exam
        fields = '__all__'

class ExamResultSerializer(serializers.ModelSerializer):
    student_name = serializers.CharField(source='student.full_name', read_only=True)
    exam_name = serializers.CharField(source='exam.exam_name', read_only=True)
    subject_name = serializers.CharField(source='exam.subject.name', read_only=True)
    grade_color = serializers.SerializerMethodField()
    
    class Meta:
        model = ExamResult
        fields = '__all__'
    
    def get_grade_color(self, obj):
        colors = {
            'A+': '#00C853',
            'A': '#00E676',
            'B': '#FFEB3B',
            'C': '#FF9800',
            'D': '#FF5722',
            'E': '#F44336',
            'F': '#D32F2F',
        }
        return colors.get(obj.grade, '#000000')

class TimetableSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    teacher_name = serializers.CharField(source='teacher.full_name', read_only=True)
    
    class Meta:
        model = Timetable
        fields = '__all__'

class BulkAttendanceSerializer(serializers.Serializer):
    """For bulk attendance upload from desktop"""
    date = serializers.DateField()
    class_name = serializers.CharField()
    attendance_data = serializers.ListField(
        child=serializers.DictField()
    )