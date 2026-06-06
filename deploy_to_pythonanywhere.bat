@echo off
echo ========================================
echo   Student Management System
echo   Deployment Package Creator
echo ========================================
echo.

echo Creating deployment folder...
mkdir deploy_package 2>nul
mkdir deploy_package\school_api 2>nul
mkdir deploy_package\core 2>nul
mkdir deploy_package\core\templates 2>nul
mkdir deploy_package\core\templates\mobile 2>nul
mkdir deploy_package\school_api 2>nul

echo Copying Django project files...
xcopy /E /I /Y django_backend\school_api\* deploy_package\school_api\

echo Copying core app files...
xcopy /E /I /Y django_backend\school_api\core deploy_package\core\

echo Creating requirements.txt...
(
echo Django==4.2.7
echo djangorestframework==3.14.0
echo django-cors-headers==4.3.1
echo djangorestframework-simplejwt==5.3.0
echo django-filter==23.5
echo twilio==8.10.0
echo python-decouple==3.8
echo gunicorn==21.2.0
echo whitenoise==6.6.0
echo mysqlclient==2.2.0
echo pillow==10.1.0
) > deploy_package\requirements.txt

echo Creating .env example...
(
echo SECRET_KEY=your-super-secret-key-change-this
echo DB_PASSWORD=your-database-password
echo TWILIO_ACCOUNT_SID=your-twilio-sid
echo TWILIO_AUTH_TOKEN=your-twilio-token
echo EMAIL_HOST_USER=your-email@gmail.com
echo EMAIL_HOST_PASSWORD=your-app-password
) > deploy_package\.env.example

echo Creating PythonAnywhere WSGI file...
(
echo import os
echo import sys
echo.
echo path = '/home/yourusername/school_api'
echo if path not in sys.path:
echo     sys.path.append(path)
echo.
echo os.environ['DJANGO_SETTINGS_MODULE'] = 'school_api.settings_production'
echo.
echo from django.core.wsgi import get_wsgi_application
echo from whitenoise import WhiteNoise
echo.
echo application = get_wsgi_application()
echo application = WhiteNoise(application, root='/home/yourusername/school_api/staticfiles')
) > deploy_package\pythonanywhere_wsgi.py

echo Creating production settings...
(
echo from pathlib import Path
echo from decouple import config
echo import os
echo.
echo BASE_DIR = Path(__file__).resolve().parent.parent
echo.
echo SECRET_KEY = config('SECRET_KEY')
echo DEBUG = False
echo ALLOWED_HOSTS = ['yourusername.pythonanywhere.com', 'www.yourusername.pythonanywhere.com']
echo.
echo INSTALLED_APPS = [
echo     'django.contrib.admin',
echo     'django.contrib.auth',
echo     'django.contrib.contenttypes',
echo     'django.contrib.sessions',
echo     'django.contrib.messages',
echo     'whitenoise.runserver_nostatic',
echo     'django.contrib.staticfiles',
echo     'rest_framework',
echo     'corsheaders',
echo     'rest_framework_simplejwt',
echo     'core',
echo ]
echo.
echo MIDDLEWARE = [
echo     'django.middleware.security.SecurityMiddleware',
echo     'whitenoise.middleware.WhiteNoiseMiddleware',
echo     'corsheaders.middleware.CorsMiddleware',
echo     'django.contrib.sessions.middleware.SessionMiddleware',
echo     'django.middleware.common.CommonMiddleware',
echo     'django.middleware.csrf.CsrfViewMiddleware',
echo     'django.contrib.auth.middleware.AuthenticationMiddleware',
echo     'django.contrib.messages.middleware.MessageMiddleware',
echo     'django.middleware.clickjacking.XFrameOptionsMiddleware',
echo ]
echo.
echo ROOT_URLCONF = 'school_api.urls'
echo.
echo TEMPLATES = [
echo     {
echo         'BACKEND': 'django.template.backends.django.DjangoTemplates',
echo         'DIRS': [BASE_DIR / 'templates'],
echo         'APP_DIRS': True,
echo         'OPTIONS': {
echo             'context_processors': [
echo                 'django.template.context_processors.debug',
echo                 'django.template.context_processors.request',
echo                 'django.contrib.auth.context_processors.auth',
echo                 'django.contrib.messages.context_processors.messages',
echo             ],
echo         },
echo     },
echo ]
echo.
echo WSGI_APPLICATION = 'school_api.wsgi.application'
echo.
echo DATABASES = {
echo     'default': {
echo         'ENGINE': 'django.db.backends.mysql',
echo         'NAME': 'yourusername$school_db',
echo         'USER': 'yourusername',
echo         'PASSWORD': config('DB_PASSWORD'),
echo         'HOST': 'yourusername.mysql.pythonanywhere-services.com',
echo         'PORT': '3306',
echo     }
echo }
echo.
echo AUTH_PASSWORD_VALIDATORS = [
echo     {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
echo     {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
echo     {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
echo     {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
echo ]
echo.
echo LANGUAGE_CODE = 'en-us'
echo TIME_ZONE = 'UTC'
echo USE_I18N = True
echo USE_TZ = True
echo.
echo STATIC_URL = '/static/'
echo STATIC_ROOT = BASE_DIR / 'staticfiles'
echo STATICFILES_STORAGE = 'whitenoise.storage.CompressedManifestStaticFilesStorage'
echo.
echo MEDIA_URL = '/media/'
echo MEDIA_ROOT = BASE_DIR / 'media'
echo.
echo DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
echo.
echo CORS_ALLOWED_ORIGINS = [
echo     "http://localhost:8000",
echo     "https://yourusername.pythonanywhere.com",
echo ]
echo CORS_ALLOW_CREDENTIALS = True
echo.
echo REST_FRAMEWORK = {
echo     'DEFAULT_AUTHENTICATION_CLASSES': [
echo         'rest_framework_simplejwt.authentication.JWTAuthentication',
echo     ],
echo     'DEFAULT_PERMISSION_CLASSES': [
echo         'rest_framework.permissions.IsAuthenticated',
echo     ],
echo }
echo.
echo TWILIO_ACCOUNT_SID = config('TWILIO_ACCOUNT_SID', default='')
echo TWILIO_AUTH_TOKEN = config('TWILIO_AUTH_TOKEN', default='')
echo TWILIO_WHATSAPP_NUMBER = config('TWILIO_WHATSAPP_NUMBER', default='')
echo.
echo EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
echo EMAIL_HOST = 'smtp.gmail.com'
echo EMAIL_PORT = 587
echo EMAIL_USE_TLS = True
echo EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
echo EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
) > deploy_package\school_api\settings_production.py

echo Creating manage.py for deployment...
(
echo #!/usr/bin/env python
echo import os
echo import sys
echo.
echo if __name__ == '__main__':
echo     os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'school_api.settings_production')
echo     try:
echo         from django.core.management import execute_from_command_line
echo     except ImportError as exc:
echo         raise ImportError(
echo             "Couldn't import Django"
echo         ) from exc
echo     execute_from_command_line(sys.argv)
) > deploy_package\manage.py

echo Creating README...
(
echo # Student Management System - Deployment Package
echo.
echo ## Quick Deployment Steps:
echo.
echo 1. Create PythonAnywhere account
echo 2. Upload this folder contents
echo 3. Create MySQL database
echo 4. Run: pip install -r requirements.txt
echo 5. Run: python manage.py migrate
echo 6. Run: python manage.py createsuperuser
echo 7. Run: python manage.py collectstatic
echo 8. Configure web app with WSGI file
echo.
echo ## Your API will be available at:
echo https://yourusername.pythonanywhere.com/api/
echo.
echo For detailed instructions, see the documentation.
) > deploy_package\README.txt

echo.
echo ========================================
echo ✅ Deployment package created!
echo ========================================
echo.
echo Package location: deploy_package\
echo.
echo Next steps:
echo 1. Go to https://www.pythonanywhere.com
echo 2. Sign up for a free account
echo 3. Upload all files from 'deploy_package' folder
echo 4. Follow the PythonAnywhere setup guide
echo.
pause