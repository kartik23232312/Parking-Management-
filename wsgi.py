"""
ParkSmart — Standard PEP 3333 WSGI Entry Point
============================================
Used by production web servers such as Gunicorn, uWSGI, Waitress,
Render, Railway, and PythonAnywhere:
    gunicorn wsgi:application
"""

from web.app import create_app

application = create_app()
app = application
