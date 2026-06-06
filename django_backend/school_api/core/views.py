from rest_framework import viewsets, status, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.db.models import Count, Avg, Q
from django.utils import timezone
from datetime import datetime, timedelta
from django.core.mail import send_mail
from twilio.rest import Client
from django.conf import settings
from .models import *
from .serializers import *
from django_filters.rest_framework import DjangoFilterBackend

class StudentViewSet(viewsets.ModelViewSet):
    queryset = Student.objects.all()
    serializer_class = StudentSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['class_name', 'section', 'is_active']
    search_fields = ['first_name', 'last_name', 'admission_number', 'parent_phone']
    
    @action(detail=False, methods=['post'])
    def bulk_create(self, request):
        """Create multiple students at once (for sync from desktop)"""
        serializer = StudentSerializer(data=request.data, many=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['get'])
    def attendance(self, request, pk=None):
        student = self.get_object()
        attendance = student.attendances.all()
        serializer = AttendanceSerializer(attendance, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def results(self, request, pk=None):
        student = self.get_object()
        results = student.exam_results.all()
        serializer = ExamResultSerializer(results, many=True)
        return Response(serializer.data)

class TeacherViewSet(viewsets.ModelViewSet):
    queryset = Teacher.objects.all()
    serializer_class = TeacherSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    search_fields = ['first_name', 'last_name', 'employee_id']
    
    @action(detail=False, methods=['get'])
    def available_for_subject(self, request):
        """Find teachers qualified for a subject"""
        subject = request.query_params.get('subject')
        qualification = request.query_params.get('qualification')
        
        queryset = self.get_queryset()
        if qualification:
            queryset = queryset.filter(qualification__icontains=qualification)
        
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

class AttendanceViewSet(viewsets.ModelViewSet):
    queryset = Attendance.objects.all()
    serializer_class = AttendanceSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['student__class_name', 'date', 'status']
    
    @action(detail=False, methods=['post'])
    def bulk_mark(self, request):
        """Mark attendance for multiple students at once"""
        date = request.data.get('date')
        class_name = request.data.get('class_name')
        attendance_data = request.data.get('attendance_data', [])
        
        results = []
        for data in attendance_data:
            student_id = data.get('student_id')
            status_val = data.get('status')
            remarks = data.get('remarks', '')
            
            attendance, created = Attendance.objects.update_or_create(
                student_id=student_id,
                date=date,
                defaults={
                    'status': status_val,
                    'remarks': remarks,
                    'marked_by': request.user
                }
            )
            results.append(AttendanceSerializer(attendance).data)
            
            # Send WhatsApp for absent students
            if status_val == 'absent':
                student = Student.objects.get(id=student_id)
                self.send_absence_notification(student, date)
        
        return Response(results, status=status.HTTP_201_CREATED)
    
    def send_absence_notification(self, student, date):
        """Send WhatsApp message to parent for absent student"""
        try:
            client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            message = f"Dear Parent, {student.full_name()} was absent on {date}. Please ensure regular attendance."
            
            client.messages.create(
                body=message,
                from_=f'whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}',
                to=f'whatsapp:{student.parent_phone}'
            )
        except Exception as e:
            print(f"WhatsApp error: {e}")
    
    @action(detail=False, methods=['get'])
    def report(self, request):
        """Get attendance report for a class/date range"""
        class_name = request.query_params.get('class_name')
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        queryset = self.get_queryset()
        
        if class_name:
            queryset = queryset.filter(student__class_name=class_name)
        if start_date:
            queryset = queryset.filter(date__gte=start_date)
        if end_date:
            queryset = queryset.filter(date__lte=end_date)
        
        # Calculate statistics
        stats = queryset.aggregate(
            total=Count('id'),
            present=Count('id', filter=Q(status='present')),
            absent=Count('id', filter=Q(status='absent')),
            late=Count('id', filter=Q(status='late')),
        )
        
        return Response({
            'data': AttendanceSerializer(queryset, many=True).data,
            'statistics': stats
        })

class ExamViewSet(viewsets.ModelViewSet):
    queryset = Exam.objects.all()
    serializer_class = ExamSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['class_name', 'exam_type']
    
    @action(detail=True, methods=['post'])
    def publish_results(self, request, pk=None):
        exam = self.get_object()
        results = exam.results.select_related('student').all()
        
        # Send results to parents via WhatsApp/Email
        for result in results:
            if result.student.parent_phone:
                message = f"Dear Parent, {result.student.full_name()} scored {result.marks_obtained}/{exam.total_marks} ({result.percentage:.1f}%) in {exam.exam_name} - {exam.subject.name}. Grade: {result.grade}"
                self.send_result_notification(result.student.parent_phone, message)
            
            if result.student.parent_email:
                send_mail(
                    f'Exam Result - {exam.exam_name}',
                    f"Dear Parent,\n\n{result.student.full_name()} has secured {result.marks_obtained} out of {exam.total_marks} marks ({result.percentage:.1f}%) in {exam.exam_name}.\n\nGrade: {result.grade}\n\nBest regards,\nSchool Management",
                    settings.EMAIL_HOST_USER,
                    [result.student.parent_email],
                    fail_silently=True,
                )
        
        return Response({'status': 'Results published successfully'})
    
    def send_result_notification(self, phone, message):
        try:
            client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            client.messages.create(
                body=message,
                from_=f'whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}',
                to=f'whatsapp:{phone}'
            )
        except Exception as e:
            print(f"WhatsApp error: {e}")

class ExamResultViewSet(viewsets.ModelViewSet):
    queryset = ExamResult.objects.all()
    serializer_class = ExamResultSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['exam', 'student__class_name']
    
    @action(detail=False, methods=['get'])
    def rankings(self, request):
        """Get position-wise results with colors"""
        exam_id = request.query_params.get('exam_id')
        class_name = request.query_params.get('class_name')
        
        queryset = self.get_queryset()
        if exam_id:
            queryset = queryset.filter(exam_id=exam_id)
        if class_name:
            queryset = queryset.filter(student__class_name=class_name)
        
        # Order by marks to get positions
        queryset = queryset.order_by('-marks_obtained')
        
        results = []
        for position, result in enumerate(queryset, 1):
            data = ExamResultSerializer(result).data
            data['position'] = position
            data['position_color'] = self.get_position_color(position)
            results.append(data)
        
        return Response(results)
    
    def get_position_color(self, position):
        if position == 1:
            return '#FFD700'  # Gold
        elif position == 2:
            return '#C0C0C0'  # Silver
        elif position == 3:
            return '#CD7F32'  # Bronze
        else:
            return '#FFFFFF'

class TimetableViewSet(viewsets.ModelViewSet):
    queryset = Timetable.objects.all()
    serializer_class = TimetableSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['class_name', 'day', 'teacher']
    
    @action(detail=False, methods=['post'])
    def auto_generate(self, request):
        """Auto-generate timetable based on subjects and teacher qualification"""
        class_name = request.data.get('class_name')
        academic_year = request.data.get('academic_year')
        
        # Get subjects for this class
        subjects = Subject.objects.filter(class_name=class_name)
        
        # Get teachers qualified for these subjects
        timetable_entries = []
        days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
        
        for day in days:
            for period in range(1, 7):  # 6 periods per day
                for subject in subjects:
                    # Find qualified teacher for this subject
                    teacher = Teacher.objects.filter(
                        subjects=subject,
                        qualification__icontains=subject.name
                    ).first()
                    
                    if teacher:
                        start_time = f"{8 + (period-1)}:00:00"
                        end_time = f"{8 + period}:00:00"
                        
                        timetable = Timetable.objects.create(
                            class_name=class_name,
                            day=day,
                            period_number=period,
                            start_time=start_time,
                            end_time=end_time,
                            subject=subject,
                            teacher=teacher,
                            room_number=f"Room {period}"
                        )
                        timetable_entries.append(timetable)
        
        serializer = TimetableSerializer(timetable_entries, many=True)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

class SyncViewSet(viewsets.ViewSet):
    """Handle synchronization between desktop and server"""
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['post'])
    def sync_students(self, request):
        """Sync students from desktop to server"""
        students_data = request.data.get('students', [])
        
        created_count = 0
        updated_count = 0
        
        for student_data in students_data:
            admission_number = student_data.get('admission_number')
            
            obj, created = Student.objects.update_or_create(
                admission_number=admission_number,
                defaults=student_data
            )
            
            if created:
                created_count += 1
            else:
                updated_count += 1
        
        # Log sync
        SyncLog.objects.create(
            device_id=request.data.get('device_id', 'unknown'),
            records_synced=len(students_data),
            status='success'
        )
        
        return Response({
            'created': created_count,
            'updated': updated_count,
            'total': len(students_data)
        })
    
    @action(detail=False, methods=['post'])
    def sync_attendance(self, request):
        """Sync attendance from desktop to server"""
        attendance_data = request.data.get('attendance', [])
        
        synced = []
        for data in attendance_data:
            attendance, created = Attendance.objects.update_or_create(
                student_id=data.get('student_id'),
                date=data.get('date'),
                defaults=data
            )
            synced.append(attendance.id)
        
        return Response({'synced_ids': synced, 'count': len(synced)})
    
    @action(detail=False, methods=['get'])
    def get_updates(self, request):
        """Get latest updates for desktop app"""
        last_sync = request.query_params.get('last_sync')
        
        # Get records updated after last_sync
        students = Student.objects.filter(updated_at__gt=last_sync) if last_sync else Student.objects.all()
        attendance = Attendance.objects.filter(date__gte=last_sync) if last_sync else Attendance.objects.all()
        
        return Response({
            'students': StudentSerializer(students, many=True).data,
            'attendance': AttendanceSerializer(attendance, many=True).data,
            'timestamp': timezone.now().isoformat()
        })