#!/bin/bash

echo "========================================"
echo "  Student Management System"
echo "  Deployment Package Creator"
echo "========================================"
echo ""

# Create deployment folder
echo "Creating deployment folder..."
mkdir -p deploy_package
mkdir -p deploy_package/school_api
mkdir -p deploy_package/core/templates/mobile

# Copy files
echo "Copying Django project files..."
cp -r django_backend/school_api/* deploy_package/school_api/ 2>/dev/null
cp -r django_backend/school_api/core deploy_package/ 2>/dev/null

# Create requirements.txt
cat > deploy_package/requirements.txt << EOF
Django==4.2.7
djangorestframework==3.14.0
django-cors-headers==4.3.1
djangorestframework-simplejwt==5.3.0
django-filter==23.5
twilio==8.10.0
python-decouple==3.8
gunicorn==21.2.0
whitenoise==6.6.0
mysqlclient==2.2.0
pillow==10.1.0
EOF

# Create .env example
cat > deploy_package/.env.example << EOF
SECRET_KEY=your-super-secret-key-change-this
DB_PASSWORD=your-database-password
TWILIO_ACCOUNT_SID=your-twilio-sid
TWILIO_AUTH_TOKEN=your-twilio-token
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password
EOF

# Create WSGI file
cat > deploy_package/pythonanywhere_wsgi.py << 'EOF'
import os
import sys

path = '/home/yourusername/school_api'
if path not in sys.path:
    sys.path.append(path)

os.environ['DJANGO_SETTINGS_MODULE'] = 'school_api.settings_production'

from django.core.wsgi import get_wsgi_application
from whitenoise import WhiteNoise

application = get_wsgi_application()
application = WhiteNoise(application, root='/home/yourusername/school_api/staticfiles')
EOF

echo ""
echo "========================================"
echo "✅ Deployment package created!"
echo "========================================"
echo ""
echo "Package location: deploy_package/"
echo ""
echo "Next steps:"
echo "1. Go to https://www.pythonanywhere.com"
echo "2. Sign up for a free account"
echo "3. Upload all files from 'deploy_package' folder"
echo "4. Follow the PythonAnywhere setup guide"