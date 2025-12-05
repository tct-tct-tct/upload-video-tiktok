from flask import Flask, request, jsonify, render_template_string, session, redirect, url_for
import os
import time
import tempfile
import json
import base64
from werkzeug.utils import secure_filename
from tiktok_uploader import upload_video
from analytics import log_upload, update_session, get_stats, get_all_uploads, delete_uploads

app = Flask(__name__)
app.secret_key = 'tocongtruong-secret-key-2025-tiktok-uploader-secure'

TEMP_DIR = tempfile.gettempdir()
DASHBOARD_PASSWORD = "TCT.mail.01@T"


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'message': 'TikTok Uploader API is running'
    }), 200


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page for dashboard"""
    if request.method == 'POST':
        password = request.form.get('password', '')
        if password == DASHBOARD_PASSWORD:
            session['authenticated'] = True
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid password'
            return render_template_string(login_template(), error=error)
    
    return render_template_string(login_template())


def login_template():
    """Login page template"""
    return '''
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Login - TikTok Uploader Dashboard</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        
        .login-container {
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            padding: 50px;
            width: 100%;
            max-width: 450px;
        }
        
        .login-header {
            text-align: center;
            margin-bottom: 40px;
        }
        
        .login-header h1 {
            color: #333;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        
        .login-header p {
            color: #666;
            font-size: 1.1em;
        }
        
        .form-group {
            margin-bottom: 25px;
        }
        
        .form-group label {
            display: block;
            color: #333;
            font-weight: 600;
            margin-bottom: 10px;
            font-size: 1.1em;
        }
        
        .form-group input {
            width: 100%;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 1em;
            transition: all 0.3s;
        }
        
        .form-group input:focus {
            outline: none;
            border-color: #667eea;
            box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
        }
        
        .submit-btn {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 1.1em;
            font-weight: 600;
            cursor: pointer;
            transition: transform 0.3s;
        }
        
        .submit-btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 20px rgba(102, 126, 234, 0.3);
        }
        
        .error {
            background: #f8d7da;
            color: #721c24;
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 20px;
            border-left: 4px solid #dc3545;
        }
        
        .icon {
            font-size: 3em;
            margin-bottom: 20px;
        }
    </style>
</head>
<body>
    <div class="login-container">
        <div class="login-header">
            <div class="icon">🔐</div>
            <h1>Dashboard Login</h1>
            <p>TikTok Uploader Analytics</p>
        </div>
        
        {% if error %}
        <div class="error">
            ❌ {{ error }}
        </div>
        {% endif %}
        
        <form method="POST">
            <div class="form-group">
                <label for="password">Password</label>
                <input 
                    type="password" 
                    id="password" 
                    name="password" 
                    placeholder="Enter dashboard password"
                    required
                    autofocus
                >
            </div>
            
            <button type="submit" class="submit-btn">
                🚀 Access Dashboard
            </button>
        </form>
    </div>
</body>
</html>
    '''


@app.route('/logout')
def logout():
    """Logout and clear session"""
    session.pop('authenticated', None)
    return redirect(url_for('login'))


@app.route('/api/delete-uploads', methods=['POST'])
def api_delete_uploads():
    """Delete uploads by IDs - requires authentication"""
    # Check authentication
    if not session.get('authenticated'):
        return jsonify({
            'success': False,
            'error': 'Unauthorized'
        }), 401
    
    try:
        data = request.get_json()
        upload_ids = data.get('ids', [])
        
        if not upload_ids:
            return jsonify({
                'success': False,
                'error': 'No IDs provided'
            }), 400
        
        # Delete uploads
        deleted_count = delete_uploads(upload_ids)
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count,
            'message': f'Deleted {deleted_count} upload(s)'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/dashboard')
def dashboard():
    """Dashboard endpoint - requires authentication"""
    if not session.get('authenticated'):
        return redirect(url_for('login'))
    
    # Get limit parameter (default 50, or 'all')
    limit = request.args.get('limit', '50')
    
    stats = get_stats()
    
    if limit == 'all':
        recent_uploads = get_all_uploads()
        showing_all = True
    else:
        recent_uploads = stats['recent_uploads']
        showing_all = False
    
    html = f'''
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TikTok Uploader - Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f5f7fa;
            padding: 20px;
        }}
        
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        
        .stat-card {{
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            transition: transform 0.3s;
        }}
        
        .stat-card:hover {{
            transform: translateY(-5px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.15);
        }}
        
        .stat-value {{
            font-size: 2.5em;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }}
        
        .stat-label {{
            color: #666;
            font-size: 1.1em;
        }}
        
        .stat-icon {{
            font-size: 2em;
            margin-bottom: 10px;
        }}
        
        .chart-container {{
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }}
        
        .recent-uploads {{
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        
        .recent-uploads h2 {{
            margin-bottom: 20px;
            color: #333;
        }}
        
        .upload-item {{
            padding: 15px;
            border-bottom: 1px solid #eee;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        
        .upload-item:last-child {{
            border-bottom: none;
        }}
        
        .status-badge {{
            padding: 5px 15px;
            border-radius: 20px;
            font-size: 0.85em;
            font-weight: bold;
        }}
        
        .status-success {{
            background: #d4edda;
            color: #155724;
        }}
        
        .status-failed {{
            background: #f8d7da;
            color: #721c24;
        }}
        
        .status-error {{
            background: #fff3cd;
            color: #856404;
        }}
        
        .refresh-btn {{
            position: fixed;
            bottom: 30px;
            right: 30px;
            background: #667eea;
            color: white;
            border: none;
            padding: 15px 30px;
            border-radius: 50px;
            font-size: 1em;
            cursor: pointer;
            box-shadow: 0 4px 6px rgba(0,0,0,0.2);
            transition: all 0.3s;
        }}
        
        .refresh-btn:hover {{
            background: #764ba2;
            transform: scale(1.05);
        }}
        
        .delete-btn {{
            display: inline-block;
            padding: 12px 30px;
            background: linear-gradient(135deg, #dc3545 0%, #c82333 100%);
            color: white;
            text-decoration: none;
            border: none;
            border-radius: 25px;
            font-weight: bold;
            font-size: 1em;
            cursor: pointer;
            transition: transform 0.3s, box-shadow 0.3s;
        }}
        
        .delete-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(220, 53, 69, 0.3);
        }}
        
        .delete-btn:disabled {{
            background: linear-gradient(135deg, #999 0%, #777 100%);
            cursor: not-allowed;
            transform: none;
        }}
        
        .auto-refresh {{
            color: #666;
            text-align: center;
            margin-top: 10px;
            font-size: 0.9em;
        }}
        
        .copy-btn {{
            cursor: pointer;
            padding: 2px 8px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 4px;
            font-size: 0.8em;
            margin-left: 5px;
            transition: background 0.3s;
        }}
        
        .copy-btn:hover {{
            background: #764ba2;
        }}
        
        .copy-btn:active {{
            background: #28a745;
        }}
        
        .truncated {{
            font-family: monospace;
            color: #666;
        }}
        
        .view-all-btn {{
            display: inline-block;
            padding: 12px 30px;
            background: linear-gradient(135deg, #28a745 0%, #20c997 100%);
            color: white;
            text-decoration: none;
            border-radius: 25px;
            font-weight: bold;
            margin: 20px 0;
            transition: transform 0.3s;
        }}
        
        .view-all-btn:hover {{
            transform: translateY(-2px);
            box-shadow: 0 4px 8px rgba(40, 167, 69, 0.3);
        }}
        
        .logout-btn {{
            position: fixed;
            top: 30px;
            right: 30px;
            background: #dc3545;
            color: white;
            padding: 10px 20px;
            border-radius: 20px;
            text-decoration: none;
            font-weight: bold;
            transition: all 0.3s;
        }}
        
        .logout-btn:hover {{
            background: #c82333;
            transform: scale(1.05);
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        
        th {{
            background: #f8f9fa;
            padding: 12px;
            text-align: left;
            border-bottom: 2px solid #dee2e6;
            font-weight: 600;
        }}
        
        td {{
            padding: 12px;
            border-bottom: 1px solid #eee;
        }}
        
        tr:hover {{
            background: #f8f9fa;
        }}
    </style>
</head>
<body>
    <a href="/logout" class="logout-btn">🚪 Logout</a>
    
    <div class="header">
        <h1>📊 TikTok Uploader Dashboard</h1>
        <p>Real-time monitoring and analytics</p>
    </div>
    
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-icon">📹</div>
            <div class="stat-value">{stats['total_uploads']}</div>
            <div class="stat-label">Total Uploads</div>
        </div>
        
        <div class="stat-card">
            <div class="stat-icon">✅</div>
            <div class="stat-value">{stats['successful_uploads']}</div>
            <div class="stat-label">Successful</div>
        </div>
        
        <div class="stat-card">
            <div class="stat-icon">❌</div>
            <div class="stat-value">{stats['failed_uploads']}</div>
            <div class="stat-label">Failed</div>
        </div>
        
        <div class="stat-card">
            <div class="stat-icon">👥</div>
            <div class="stat-value">{stats['active_users']}</div>
            <div class="stat-label">Active Users (5min)</div>
        </div>
    </div>
    
    <div class="chart-container">
        <h2>📈 Uploads by Hour (Last 24h)</h2>
        <canvas id="hourlyChart"></canvas>
    </div>
    
    <div class="recent-uploads">
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
            <h2>📝 Recent Uploads {'(All)' if showing_all else '(Last 50)'}</h2>
            <div style="display: flex; gap: 10px;">
                <button id="deleteSelectedBtn" class="delete-btn" style="display: none;">🗑️ Delete Selected</button>
            '''
    
    if not showing_all:
        html += f'''
                <a href="/dashboard?limit=all" class="view-all-btn">📋 View All ({stats['total_uploads']} uploads)</a>
        '''
    else:
        html += '''
                <a href="/dashboard" class="view-all-btn">📋 View Last 50</a>
        '''
    
    html += '''
            </div>
        </div>
        <table>
            <thead>
                <tr>
                    <th style="width: 40px;"><input type="checkbox" id="selectAll"></th>
                    <th>Title</th>
                    <th>TikTok URL</th>
                    <th>Cookie</th>
                    <th>Time</th>
                    <th style="text-align: center;">Status</th>
                </tr>
            </thead>
            <tbody>
        '''
    
    # Add recent uploads
    for upload in recent_uploads:
        upload_id = upload[0]  # ID is first column now
        title = upload[1][:40]
        if len(upload[1]) > 40:
            title = title + '…'
        status = upload[2]
        timestamp = upload[3]
        duration = upload[4]
        ip = upload[5]
        share_url = upload[6] if len(upload) > 6 and upload[6] else ''
        cookie_user = upload[7] if len(upload) > 7 and upload[7] else ''
        
        # Create clickable link if share_url exists
        if share_url:
            # Escape HTML and encode for data attribute
            share_url_b64 = base64.b64encode(share_url.encode('utf-8')).decode('utf-8')
            url_display = (
                '<a href="' + share_url + '" target="_blank" style="color: #667eea; text-decoration: none;">' + 
                share_url + '</a> ' +
                '<button class="copy-btn" data-b64="' + share_url_b64 + '">📋</button>'
            )
        else:
            url_display = '<span style="color: #999;">N/A</span>'
        
        # Display cookie (handle None/empty)
        if cookie_user:
            cookie_short = cookie_user[:15]
            ellipsis = '…'  # Unicode ellipsis
            if len(cookie_user) > 15:
                cookie_short = cookie_short + ellipsis
            # Escape HTML and encode for data attribute
            cookie_user_b64 = base64.b64encode(cookie_user.encode('utf-8')).decode('utf-8')
            cookie_display = (
                '<span class="truncated">' + cookie_short + '</span>' +
                '<button class="copy-btn" data-b64="' + cookie_user_b64 + '">📋</button>'
            )
        else:
            cookie_display = '<span style="color: #999;">N/A</span>'
        
        html += f'''
            <tr>
                <td style="text-align: center;"><input type="checkbox" class="upload-checkbox" data-id="{upload_id}"></td>
                <td>
                    <strong>{title}</strong><br>
                    <small style="color: #666;">IP: {ip} | {duration:.2f}s</small>
                </td>
                <td>{url_display}</td>
                <td>{cookie_display}</td>
                <td>
                    <small>{timestamp}</small>
                </td>
                <td style="text-align: center;">
                    <span class="status-badge status-{status}">{status.upper()}</span>
                </td>
            </tr>
        '''
    
    html += '''
            </tbody>
        </table>
    </div>
    
    <button class="refresh-btn" onclick="location.reload()">🔄 Refresh</button>
    <div class="auto-refresh">Auto-refresh in <span id="countdown">30</span>s</div>
    
    <script>
        // Copy to clipboard function
        document.addEventListener('click', function(e) {
            if (e.target.classList.contains('copy-btn')) {
                const button = e.target;
                const base64Text = button.getAttribute('data-b64');
                
                if (!base64Text) {
                    alert('No data to copy');
                    return;
                }
                
                // Decode base64 to get original text
                let text;
                try {
                    text = atob(base64Text);
                } catch (err) {
                    alert('Failed to decode: ' + err);
                    return;
                }
                
                // Create temporary textarea
                const textarea = document.createElement('textarea');
                textarea.value = text;
                textarea.style.position = 'fixed';
                textarea.style.left = '-9999px';
                document.body.appendChild(textarea);
                textarea.select();
                
                try {
                    document.execCommand('copy');
                    showCopySuccess(button);
                } catch (err) {
                    alert('Copy failed: ' + err);
                }
                
                document.body.removeChild(textarea);
            }
        });
        
        function showCopySuccess(button) {
            const originalText = button.innerHTML;
            const originalBg = button.style.background;
            button.innerHTML = '✅';
            button.style.background = '#28a745';
            
            setTimeout(function() {
                button.innerHTML = originalText;
                button.style.background = originalBg || '#667eea';
            }, 1500);
        }
    '''
    
    # Prepare chart data outside of template string
    hourly_data = dict(stats['hourly_stats'])
    chart_data_json = json.dumps(hourly_data)
    
    html += f'''
        // Hourly chart
        const hourlyData = {chart_data_json};
        const hours = Object.keys(hourlyData).map(h => h + ':00');
        const counts = Object.values(hourlyData);
        
        const ctx = document.getElementById('hourlyChart').getContext('2d');
        new Chart(ctx, {{
            type: 'bar',
            data: {{
                labels: hours,
                datasets: [{{
                    label: 'Uploads',
                    data: counts,
                    backgroundColor: 'rgba(102, 126, 234, 0.5)',
                    borderColor: 'rgba(102, 126, 234, 1)',
                    borderWidth: 2
                }}]
            }},
            options: {{
                responsive: true,
                scales: {{
                    y: {{
                        beginAtZero: true,
                        ticks: {{
                            stepSize: 1
                        }}
                    }}
                }}
            }}
        }});
        
        // Auto refresh countdown
        let countdown = 30;
        setInterval(() => {{
            countdown--;
            document.getElementById('countdown').textContent = countdown;
            if (countdown === 0) {{
                location.reload();
            }}
        }}, 1000);
        
        // Select All checkbox functionality
        const selectAllCheckbox = document.getElementById('selectAll');
        const uploadCheckboxes = document.querySelectorAll('.upload-checkbox');
        const deleteBtn = document.getElementById('deleteSelectedBtn');
        
        selectAllCheckbox.addEventListener('change', function() {{
            uploadCheckboxes.forEach(checkbox => {{
                checkbox.checked = this.checked;
            }});
            updateDeleteButton();
        }});
        
        uploadCheckboxes.forEach(checkbox => {{
            checkbox.addEventListener('change', function() {{
                updateDeleteButton();
                // Update select all state
                const allChecked = Array.from(uploadCheckboxes).every(cb => cb.checked);
                const someChecked = Array.from(uploadCheckboxes).some(cb => cb.checked);
                selectAllCheckbox.checked = allChecked;
                selectAllCheckbox.indeterminate = someChecked && !allChecked;
            }});
        }});
        
        function updateDeleteButton() {{
            const checkedCount = Array.from(uploadCheckboxes).filter(cb => cb.checked).length;
            if (checkedCount > 0) {{
                deleteBtn.style.display = 'inline-block';
                deleteBtn.textContent = `🗑️ Delete Selected (${{checkedCount}})`;
            }} else {{
                deleteBtn.style.display = 'none';
            }}
        }}
        
        deleteBtn.addEventListener('click', function() {{
            const selectedIds = Array.from(uploadCheckboxes)
                .filter(cb => cb.checked)
                .map(cb => parseInt(cb.dataset.id));
            
            if (selectedIds.length === 0) {{
                alert('No uploads selected');
                return;
            }}
            
            const confirmMsg = `Are you sure you want to delete ${{selectedIds.length}} upload(s)?`;
            if (!confirm(confirmMsg)) {{
                return;
            }}
            
            deleteBtn.disabled = true;
            deleteBtn.textContent = '⏳ Deleting...';
            
            fetch('/api/delete-uploads', {{
                method: 'POST',
                headers: {{
                    'Content-Type': 'application/json'
                }},
                body: JSON.stringify({{ ids: selectedIds }})
            }})
            .then(response => response.json())
            .then(data => {{
                if (data.success) {{
                    alert(`Successfully deleted ${{data.deleted_count}} upload(s)`);
                    location.reload();
                }} else {{
                    alert('Error: ' + data.error);
                    deleteBtn.disabled = false;
                    deleteBtn.textContent = '🗑️ Delete Selected';
                }}
            }})
            .catch(error => {{
                alert('Error: ' + error);
                deleteBtn.disabled = false;
                deleteBtn.textContent = '🗑️ Delete Selected';
            }});
        }});
    </script>
</body>
</html>
    '''
    return html


@app.route('/api/upload', methods=['POST'])
def upload_tiktok_video():
    start_time = time.time()
    user_ip = request.remote_addr
    user_agent = request.headers.get('User-Agent', 'Unknown')
    
    # Update session
    update_session(user_ip, user_agent)
    
    try:
        # Validate video file
        if 'video' not in request.files:
            return jsonify({
                'success': False,
                'error': 'No video file provided'
            }), 400
        
        video_file = request.files['video']
        
        if video_file.filename == '':
            return jsonify({
                'success': False,
                'error': 'No video file selected'
            }), 400
        
        # Validate required parameters
        cookies_string = request.form.get('cookies')
        title = request.form.get('title')
        
        if not cookies_string:
            return jsonify({
                'success': False,
                'error': 'cookies parameter is required (cookie string format)'
            }), 400
        
        if not title:
            return jsonify({
                'success': False,
                'error': 'title parameter is required'
            }), 400
        
        # Get optional parameters with defaults
        schedule_time = int(request.form.get('schedule_time', 0))
        allow_comment = int(request.form.get('allow_comment', 1))
        allow_duet = int(request.form.get('allow_duet', 0))
        allow_stitch = int(request.form.get('allow_stitch', 0))
        visibility_type = int(request.form.get('visibility_type', 0))
        brand_organic_type = int(request.form.get('brand_organic_type', 0))
        branded_content_type = int(request.form.get('branded_content_type', 0))
        ai_label = int(request.form.get('ai_label', 0))
        proxy = request.form.get('proxy', None)
        
        # Convert Unix timestamp to seconds from now if needed
        if schedule_time > 1700000000:  # If it's a Unix timestamp (after year 2023)
            current_time = int(time.time())
            schedule_time = schedule_time - current_time
            
            if schedule_time < 0:
                return jsonify({
                    'success': False,
                    'error': 'Schedule time cannot be in the past'
                }), 400
        
        # Save uploaded video to temporary location
        filename = secure_filename(video_file.filename)
        if not filename.endswith(('.mp4', '.webm', '.mov', '.avi')):
            return jsonify({
                'success': False,
                'error': 'Invalid video format. Supported formats: mp4, webm, mov, avi'
            }), 400
        
        # Generate unique filename with timestamp
        timestamp = str(int(time.time() * 1000))
        video_filename = f"{timestamp}_{filename}"
        video_path = os.path.join(TEMP_DIR, video_filename)
        
        # Save the video file
        video_file.save(video_path)
        
        # Perform validation
        if schedule_time and (schedule_time > 864000 or schedule_time < 900):
            os.remove(video_path)
            return jsonify({
                'success': False,
                'error': 'Schedule time must be between 900 seconds (15 min) and 864000 seconds (10 days)'
            }), 400
        
        if len(title) > 2200:
            os.remove(video_path)
            return jsonify({
                'success': False,
                'error': 'Title must be less than 2200 characters'
            }), 400
        
        if schedule_time != 0 and visibility_type == 1:
            os.remove(video_path)
            return jsonify({
                'success': False,
                'error': 'Private videos cannot be scheduled'
            }), 400
        
        # Upload video to TikTok
        result = upload_video(
            cookies_string=cookies_string,
            video=video_path,
            title=title,
            schedule_time=schedule_time,
            allow_comment=allow_comment,
            allow_duet=allow_duet,
            allow_stitch=allow_stitch,
            visibility_type=visibility_type,
            brand_organic_type=brand_organic_type,
            branded_content_type=branded_content_type,
            ai_label=ai_label,
            proxy=proxy
        )
        
        # Clean up temporary file
        try:
            os.remove(video_path)
        except Exception as e:
            print(f"Warning: Could not delete temporary file: {e}")
        
        # Store full cookie string for tracking
        cookie_user = cookies_string if cookies_string else ""
        
        # Check if result is dict (new format) or boolean (old format)
        if isinstance(result, dict):
            duration = time.time() - start_time
            
            if result.get('success'):
                share_url = result.get('data', {}).get('share_url', '')
                log_upload(title, 'success', schedule_time, visibility_type, user_ip, duration, share_url, cookie_user)
                return jsonify(result), 200
            else:
                log_upload(title, 'failed', schedule_time, visibility_type, user_ip, duration, '', cookie_user)
                return jsonify(result), 500
        else:
            # Old boolean format
            duration = time.time() - start_time
            if result is False:
                log_upload(title, 'failed', schedule_time, visibility_type, user_ip, duration, '', cookie_user)
                return jsonify({
                    'success': False,
                    'error': 'Failed to upload video to TikTok. Check server logs for details.'
                }), 500
            
            log_upload(title, 'success', schedule_time, visibility_type, user_ip, duration, '', cookie_user)
            return jsonify({
                'success': True,
                'message': 'Video uploaded successfully' + (' and scheduled' if schedule_time > 0 else ''),
                'data': {
                    'title': title,
                    'schedule_time': schedule_time,
                    'visibility_type': visibility_type
                }
            }), 200
        
    except Exception as e:
        # Clean up file if exists
        if 'video_path' in locals() and os.path.exists(video_path):
            try:
                os.remove(video_path)
            except:
                pass
        
        duration = time.time() - start_time if 'start_time' in locals() else 0
        title_log = title if 'title' in locals() else 'Unknown'
        cookie_user = cookies_string if 'cookies_string' in locals() and cookies_string else ""
        log_upload(title_log, 'error', 0, 0, user_ip, duration, '', cookie_user)
        
        print(f"Error uploading video: {str(e)}")
        
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/docs', methods=['GET'])
def api_docs():
    """API Documentation - HTML Version"""
    html = '''
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>TikTok Uploader API - Documentation</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 20px;
            line-height: 1.6;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 10px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #fe2c55 0%, #ff0050 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        
        .header p {
            font-size: 1.1em;
            opacity: 0.9;
        }
        
        .content {
            padding: 40px;
        }
        
        .section {
            margin-bottom: 40px;
        }
        
        .section h2 {
            color: #333;
            font-size: 1.8em;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 3px solid #fe2c55;
        }
        
        .endpoint {
            background: #f8f9fa;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 20px;
            border-left: 4px solid #fe2c55;
        }
        
        .method {
            display: inline-block;
            background: #28a745;
            color: white;
            padding: 5px 15px;
            border-radius: 5px;
            font-weight: bold;
            margin-right: 10px;
        }
        
        .url {
            font-family: 'Courier New', monospace;
            background: #e9ecef;
            padding: 8px 12px;
            border-radius: 5px;
            display: inline-block;
        }
        
        .params-table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }
        
        .params-table th {
            background: #667eea;
            color: white;
            padding: 12px;
            text-align: left;
            font-weight: 600;
        }
        
        .params-table td {
            padding: 12px;
            border-bottom: 1px solid #dee2e6;
        }
        
        .params-table tr:hover {
            background: #f1f3f5;
        }
        
        .required {
            color: #dc3545;
            font-weight: bold;
        }
        
        .optional {
            color: #28a745;
            font-weight: bold;
        }
        
        .code-block {
            background: #2d2d2d;
            color: #f8f8f2;
            padding: 20px;
            border-radius: 8px;
            overflow-x: auto;
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
            margin: 15px 0;
            position: relative;
        }
        
        .copy-btn {
            position: absolute;
            top: 10px;
            right: 10px;
            background: #fe2c55;
            color: white;
            border: none;
            padding: 8px 15px;
            border-radius: 5px;
            cursor: pointer;
            font-size: 0.9em;
            transition: background 0.3s;
        }
        
        .copy-btn:hover {
            background: #ff0050;
        }
        
        .copy-btn:active {
            background: #28a745;
        }
        
        .badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
        }
        
        .badge-success {
            background: #d4edda;
            color: #155724;
        }
        
        .badge-danger {
            background: #f8d7da;
            color: #721c24;
        }
        
        .badge-info {
            background: #d1ecf1;
            color: #0c5460;
        }
        
        .response-example {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            border-left: 4px solid #28a745;
        }
        
        .error-example {
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            border-left: 4px solid #dc3545;
        }
        
        .tab-container {
            margin: 20px 0;
        }
        
        .tabs {
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
        }
        
        .tab {
            padding: 10px 20px;
            background: #e9ecef;
            border: none;
            border-radius: 5px 5px 0 0;
            cursor: pointer;
            font-size: 1em;
            transition: background 0.3s;
        }
        
        .tab.active {
            background: #fe2c55;
            color: white;
        }
        
        .tab-content {
            display: none;
        }
        
        .tab-content.active {
            display: block;
        }
        
        .footer {
            background: #2d2d2d;
            color: white;
            padding: 20px;
            text-align: center;
        }
        
        .highlight {
            color: #fe2c55;
            font-weight: bold;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 TikTok Uploader API</h1>
            <p></p>Tự động đăng video lên TikTok với API đơn giản và mạnh mẽ</p>
        </div>
        
        <div class="content">
            <!-- Navigation Links -->
            <div class="section">
                <h2>🔗 Quick Links</h2>
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-top: 15px;">
                    <a href="/dashboard" style="text-decoration: none; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 15px; border-radius: 8px; text-align: center; font-weight: bold;">
                        📊 Dashboard
                    </a>
                    <a href="/health" style="text-decoration: none; background: linear-gradient(135deg, #28a745 0%, #20c997 100%); color: white; padding: 15px; border-radius: 8px; text-align: center; font-weight: bold;">
                        ❤️ Health Check
                    </a>
                </div>
            </div>
            
            <!-- Endpoint Info -->
            <div class="section">
                <h2>Endpoint</h2>
                <div class="endpoint">
                    <span class="method">POST</span>
                    <span class="url">https://tiktok.tocongtruong.works/api/upload</span>
                    <p style="margin-top: 10px;">
                        <strong>Content-Type:</strong> multipart/form-data
                    </p>
                </div>
            </div>
            
            <!-- Required Parameters -->
            <div class="section">
                <h2>Required Parameters (Bắt buộc)</h2>
                <table class="params-table">
                    <thead>
                        <tr>
                            <th>Parameter</th>
                            <th>Type</th>
                            <th>Description</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td><span class="required">video</span></td>
                            <td><span class="badge badge-danger">Binary File</span></td>
                            <td>Video file (.mp4, .webm, .mov, .avi)</td>
                        </tr>
                        <tr>
                            <td><span class="required">cookies</span></td>
                            <td><span class="badge badge-info">String</span></td>
                            <td>Cookie TikTok</td>
                        </tr>
                        <tr>
                            <td><span class="required">title</span></td>
                            <td><span class="badge badge-info">String</span></td>
                            <td>Tiêu đề của Video (tối đa 2200 kí tự)</td>
                        </tr>
                    </tbody>
                </table>
            </div>
            
            <!-- Optional Parameters -->
            <div class="section">
                <h2>Optional Parameters (Tùy chọn)</h2>
                <table class="params-table">
                    <thead>
                        <tr>
                            <th>Parameter</th>
                            <th>Type</th>
                            <th>Default</th>
                            <th>Description</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td><span class="optional">schedule_time</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Hẹn lịch đăng bài (0 = Đăng ngay, Hẹn lịch định dạng: www.unixtimestamp.com)</td>
                        </tr>
                        <tr>
                            <td><span class="optional">allow_comment</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>1</td>
                            <td>Cho phép bình luận (0=Tắt, 1=Bật)</td>
                        </tr>
                        <tr>
                            <td><span class="optional">allow_duet</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Cho phép duet (0=Tắt, 1=Bật)</td>
                        </tr>
                        <tr>
                            <td><span class="optional">allow_stitch</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Cho phép ghép (0=Tắt, 1=Bật)</td>
                        </tr>
                        <tr>
                            <td><span class="optional">visibility_type</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Chế độ bài đăng (0=Công khai, 1=Riêng tư, 2=Chỉ bạn bè)</td>
                        </tr>
                        <tr>
                            <td><span class="optional">brand_organic_type</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Loại thương hiệu</td>
                        </tr>
                        <tr>
                            <td><span class="optional">branded_content_type</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Loại nội dung thương hiệu</td>
                        </tr>
                        <tr>
                            <td><span class="optional">ai_label</span></td>
                            <td><span class="badge badge-info">Integer</span></td>
                            <td>0</td>
                            <td>Nội dung AI (0=no, 1=yes)</td>
                        </tr>
                        <tr>
                            <td><span class="optional">proxy</span></td>
                            <td><span class="badge badge-info">String</span></td>
                            <td>None</td>
                            <td>Proxy URL (http://user:pass@ip:port)</td>
                        </tr>
                    </tbody>
                </table>
            </div>
            
            <!-- Code Examples -->
            <div class="section">
                <h2>Code Mẫu</h2>
                
                <div class="tab-container">
                    <div class="tabs">
                        <button class="tab active" onclick="showTab('curl')">cURL</button>
                        <button class="tab" onclick="showTab('python')">Python</button>
                    </div>
                    
                    <div id="curl" class="tab-content active">
                        <div class="code-block">
                            <button class="copy-btn" onclick="copyCode('curl-code')">📋 Copy</button>
                            <pre id="curl-code">curl -X POST "https://tiktok.tocongtruong.works/api/upload" \\
  -F "video=@/path/to/video.mp4" \\
  -F "cookies=sessionid=abc123xyz; tt-target-idc=useast2a" \\
  -F "title=Hướng dẫn tạo 1000 video AI tự động với n8n" \\
  -F "schedule_time=0" \\
  -F "allow_comment=1" \\
  -F "allow_duet=0" \\
  -F "allow_stitch=0" \\
  -F "visibility_type=0" \\
  -F "brand_organic_type=0" \\
  -F "branded_content_type=0" \\
  -F "ai_label=1" \\
  -F "proxy=http://user:pass@123.45.67.89:8080"</pre>
                        </div>
                    </div>
                    
                    <div id="python" class="tab-content">
                        <div class="code-block">
                            <button class="copy-btn" onclick="copyCode('python-code')">📋 Copy</button>
                            <pre id="python-code">import requests
from datetime import datetime, timedelta

# Calculate Unix timestamp (schedule 2 days later)
schedule_time = int((datetime.now() + timedelta(days=2)).timestamp())

files = {"video": open("video.mp4", "rb")}
data = {
    "cookies": "sessionid=abc123; tt-target-idc=useast2a",
    "title": "Hướng dẫn tạo 1000 video AI tự động với n8n",
    "schedule_time": schedule_time,
    "allow_comment": 1,
    "allow_duet": 0,
    "allow_stitch": 0,
    "visibility_type": 0,
    "ai_label": 0,
    "proxy": "http://user:pass@123.45.67.89:8080"
}

response = requests.post("http://tiktok.tocongtruong.works/api/upload", files=files, data=data)
print(response.json())</pre>
                        </div>
                    </div>
                    
                    <div id="n8n" class="tab-content">
                        <div class="code-block">
                            <button class="copy-btn" onclick="copyCode('n8n-code')">📋 Copy</button>
                            <pre id="n8n-code">Node: HTTP Request
Method: POST
URL: http://host.docker.internal:5000/api/upload (Docker)
     http://localhost:5000/api/upload (Local)

Body Content Type: Form-Data (Multipart)

Fields:
- video (Binary File):
  Input Data Field Name: data
  Parameter Name: video

- cookies (String):
  Value: sessionid=abc123xyz; tt-target-idc=useast2a

- title (String):
  Value: {{ $json.title }}

- schedule_time (String):
  Value: {{ Math.floor(new Date("2025-11-10 15:30:00").getTime() / 1000) }}

- allow_comment: 1
- allow_duet: 0
- allow_stitch: 0
- visibility_type: 0
- ai_label: 0
- proxy: http://user:pass@123.45.67.89:8080</pre>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Response Examples -->
            <div class="section">
                <h2>✅ Response Examples</h2>
                
                <h3 style="margin: 20px 0 10px 0;">Success Response (200):</h3>
                <div class="response-example">
                    <div class="code-block">
                        <pre>{
  "success": true,
  "message": "Video uploaded successfully",
  "data": {
    "title": "Hướng dẫn tạo 1000 video AI tự động với n8n",
    "schedule_time": 0,
    "visibility_type": 0,
    "allow_comment": 1,
    "allow_duet": 0,
    "allow_stitch": 0,
    "ai_label": 1
  }
}</pre>
                    </div>
                </div>
                
                <h3 style="margin: 20px 0 10px 0;">Error Response (400/500):</h3>
                <div class="error-example">
                    <div class="code-block">
                        <pre>{
  "success": false,
  "error": "No video file provided"
}</pre>
                    </div>
                </div>
            </div>
            
            <!-- Error Codes -->
            <div class="section">
                <h2>⚠️ Error Messages</h2>
                <table class="params-table">
                    <thead>
                        <tr>
                            <th>Error Message</th>
                            <th>Cause</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td>No video file provided</td>
                            <td>Chưa có video nào được cung cấp</td>
                        </tr>
                        <tr>
                            <td>cookies parameter is required</td>
                            <td>Chưa có tham số 'cookies'</td>
                        </tr>
                        <tr>
                            <td>title parameter is required</td>
                            <td>Chưa có tham số 'title'</td>
                        </tr>
                        <tr>
                            <td>Schedule time cannot be in the past</td>
                            <td>Unixtimestamp < current time</td>
                        </tr>
                        <tr>
                            <td>Invalid video format</td>
                            <td>Video không phải .mp4, .webm, .mov, or .avi</td>
                        </tr>
                        <tr>
                            <td>Schedule time must be between 900-864000 seconds</td>
                            <td>Thời gian phải nằm trong khoảng (15 phút - 10 ngày)</td>
                        </tr>
                        <tr>
                            <td>Title must be less than 2200 characters</td>
                            <td>Độ dài tiêu đề > 2200</td>
                        </tr>
                        <tr>
                            <td>Private videos cannot be scheduled</td>
                            <td>visibility_type=1 with schedule_time>0</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="footer">
            <p>TikTok Uploader API v1.0 | Made with To Cong Truong | 2025</p>
        </div>
    </div>
    
    <script>
        function showTab(tabName) {
            // Hide all tabs
            const tabs = document.querySelectorAll('.tab-content');
            tabs.forEach(tab => tab.classList.remove('active'));
            
            const buttons = document.querySelectorAll('.tab');
            buttons.forEach(btn => btn.classList.remove('active'));
            
            // Show selected tab
            document.getElementById(tabName).classList.add('active');
            event.target.classList.add('active');
        }
        
        function copyCode(elementId) {
            const code = document.getElementById(elementId).textContent;
            navigator.clipboard.writeText(code).then(() => {
                const btn = event.target;
                const originalText = btn.textContent;
                btn.textContent = '✅ Copied!';
                setTimeout(() => {
                    btn.textContent = originalText;
                }, 2000);
            });
        }
    </script>
</body>
</html>
    '''
    return html


if __name__ == '__main__':
    print("=" * 60)
    print("TikTok Uploader Flask API")
    print("=" * 60)
    print("API Documentation: http://localhost:5050/api/docs")
    print("Health Check: http://localhost:5050/health")
    print("Upload Endpoint: http://localhost:5050/api/upload")
    print("Dashboard: http://localhost:5050/dashboard")

    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5050)
