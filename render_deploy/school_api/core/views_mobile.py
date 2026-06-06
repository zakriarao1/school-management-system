from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from datetime import datetime, date
from .models import Student, Teacher, Attendance, Exam, ExamResult, Subject
from .serializers import StudentSerializer, AttendanceSerializer, ExamResultSerializer
import json

@login_required
def mobile_dashboard(request):
    """Mobile-optimized dashboard"""
    context = {
        'active_page': 'dashboard',
        'page_title': 'Dashboard',
        'user': request.user,
    }
    
    # Statistics for teachers
    if request.user.groups.filter(name='Teacher').exists():
        teacher = Teacher.objects.filter(user=request.user).first()
        if teacher:
            subjects = teacher.subjects.all()
            context['my_subjects'] = subjects
            context['today_attendance'] = Attendance.objects.filter(
                date=date.today(),
                student__class_name__in=subjects.values_list('class_name', flat=True)
            ).count()
    
    # Statistics for admin
    elif request.user.is_superuser:
        context['total_students'] = Student.objects.count()
        context['total_teachers'] = Teacher.objects.count()
        context['present_today'] = Attendance.objects.filter(
            date=date.today(),
            status='present'
        ).count()
        context['absent_today'] = Attendance.objects.filter(
            date=date.today(),
            status='absent'
        ).count()
    
    # Statistics for parents
    else:
        # Parent view - show their children's data
        pass
    
    return render(request, 'mobile/dashboard.html', context)

@login_required
def mobile_students(request):
    """Mobile student management"""
    class_name = request.GET.get('class', '')
    
    if class_name:
        students = Student.objects.filter(class_name=class_name)
    else:
        students = Student.objects.all()
    
    # Get unique classes for filter
    classes = Student.objects.values_list('class_name', flat=True).distinct()
    
    context = {
        'active_page': 'students',
        'page_title': 'Students',
        'students': students,
        'classes': classes,
        'selected_class': class_name,
    }
    return render(request, 'mobile/students.html', context)

@login_required
def mobile_attendance(request):
    """Mobile-friendly attendance marking"""
    today = date.today()
    class_name = request.GET.get('class', '')
    
    if request.method == 'POST':
        class_name = request.POST.get('class_name')
        attendance_date = request.POST.get('date', today)
        
        students = Student.objects.filter(class_name=class_name)
        
        for student in students:
            status = request.POST.get(f'status_{student.id}')
            if status:
                attendance, created = Attendance.objects.update_or_create(
                    student=student,
                    date=attendance_date,
                    defaults={
                        'status': status,
                        'marked_by': request.user
                    }
                )
        
        messages.success(request, f'Attendance for {class_name} on {attendance_date} saved!')
        return redirect('mobile_attendance')
    
    # Get classes for dropdown
    classes = Student.objects.values_list('class_name', flat=True).distinct()
    
    # Load students if class selected
    students = []
    if class_name:
        students = Student.objects.filter(class_name=class_name)
    
    context = {
        'active_page': 'attendance',
        'page_title': 'Mark Attendance',
        'classes': classes,
        'selected_class': class_name,
        'students': students,
        'today': today,
    }
    return render(request, 'mobile/attendance.html', context)

@login_required
def mobile_results(request):
    """Mobile results viewing with position colors"""
    exam_id = request.GET.get('exam_id')
    class_name = request.GET.get('class_name')
    
    results = []
    if exam_id:
        exam = Exam.objects.get(id=exam_id)
        results_qs = ExamResult.objects.filter(exam_id=exam_id)
        
        if class_name:
            results_qs = results_qs.filter(student__class_name=class_name)
        
        # Order by marks for positions
        results_qs = results_qs.order_by('-marks_obtained')
        
        for position, result in enumerate(results_qs, 1):
            data = {
                'position': position,
                'position_color': '#FFD700' if position == 1 else '#C0C0C0' if position == 2 else '#CD7F32' if position == 3 else '#FFFFFF',
                'student_name': result.student.full_name(),
                'marks': f"{result.marks_obtained}/{result.exam.total_marks}",
                'percentage': f"{result.percentage:.1f}%",
                'grade': result.grade,
                'grade_color': get_grade_color(result.grade),
            }
            results.append(data)
    
    # Get exams for filter
    exams = Exam.objects.all()
    classes = Student.objects.values_list('class_name', flat=True).distinct()
    
    context = {
        'active_page': 'results',
        'page_title': 'Exam Results',
        'exams': exams,
        'classes': classes,
        'selected_exam': exam_id,
        'selected_class': class_name,
        'results': results,
    }
    return render(request, 'mobile/results.html', context)

@login_required
def mobile_messages(request):
    """Send WhatsApp/Email from mobile"""
    if request.method == 'POST':
        message_type = request.POST.get('message_type')
        class_name = request.POST.get('class_name')
        message = request.POST.get('message')
        
        students = Student.objects.filter(class_name=class_name) if class_name else Student.objects.all()
        
        sent_count = 0
        for student in students:
            if message_type == 'whatsapp' and student.parent_phone:
                send_whatsapp_message(student.parent_phone, f"Dear Parent of {student.full_name()},\n\n{message}")
                sent_count += 1
            elif message_type == 'email' and student.parent_email:
                send_email(student.parent_email, "School Notification", message)
                sent_count += 1
        
        messages.success(request, f"Messages sent to {sent_count} parents!")
        return redirect('mobile_messages')
    
    classes = Student.objects.values_list('class_name', flat=True).distinct()
    
    context = {
        'active_page': 'messages',
        'page_title': 'Send Messages',
        'classes': classes,
    }
    return render(request, 'mobile/messages.html', context)

@login_required
def api_mark_attendance(request):
    """AJAX endpoint for marking attendance from mobile"""
    if request.method == 'POST':
        data = json.loads(request.body)
        student_id = data.get('student_id')
        status = data.get('status')
        date_str = data.get('date', date.today().isoformat())
        
        attendance, created = Attendance.objects.update_or_create(
            student_id=student_id,
            date=date_str,
            defaults={'status': status, 'marked_by': request.user}
        )
        
        return JsonResponse({'success': True, 'message': 'Attendance marked'})
    
    return JsonResponse({'success': False, 'message': 'Invalid request'})

def get_grade_color(grade):
    colors = {
        'A+': '#00C853',
        'A': '#00E676',
        'B': '#FFEB3B',
        'C': '#FF9800',
        'D': '#FF5722',
        'E': '#F44336',
        'F': '#D32F2F',
    }
    return colors.get(grade, '#000000')

def send_whatsapp_message(phone, message):
    """Send WhatsApp message using Twilio"""
    from twilio.rest import Client
    from django.conf import settings
    
    try:
        client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        client.messages.create(
            body=message,
            from_=f'whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}',
            to=f'whatsapp:{phone}'
        )
        return True
    except:
        return False

def send_email(to_email, subject, message):
    """Send email"""
    from django.core.mail import send_mail
    from django.conf import settings
    
    try:
        send_mail(
            subject,
            message,
            settings.EMAIL_HOST_USER,
            [to_email],
            fail_silently=False,
        )
        return True
    except:
        return False