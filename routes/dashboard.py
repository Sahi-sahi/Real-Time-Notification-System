from flask import Blueprint, render_template_string
import os

dash_bp = Blueprint('dashboard', __name__)

@dash_bp.route('/')
def index():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    html_path = os.path.join(base_dir, 'templates', 'dashboard.html')
    with open(html_path, 'r', encoding='utf-8') as f:
        return render_template_string(f.read())
