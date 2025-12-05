import sqlite3
from datetime import datetime
import os

# Use environment variable or default to local path
DB_PATH = os.getenv('ANALYTICS_DB_PATH', os.path.join(os.path.dirname(__file__), 'analytics.db'))

def init_db():
    """Initialize database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Upload history table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            title TEXT,
            status TEXT,
            schedule_time INTEGER,
            visibility_type INTEGER,
            user_ip TEXT,
            duration REAL,
            share_url TEXT,
            cookie_user TEXT
        )
    ''')
    
    # Active sessions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_ip TEXT,
            last_active DATETIME DEFAULT CURRENT_TIMESTAMP,
            user_agent TEXT
        )
    ''')
    
    conn.commit()
    conn.close()

def log_upload(title, status, schedule_time, visibility_type, user_ip, duration, share_url="", cookie_user=""):
    """Log upload activity"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO uploads (title, status, schedule_time, visibility_type, user_ip, duration, share_url, cookie_user)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (title, status, schedule_time, visibility_type, user_ip, duration, share_url, cookie_user))
    
    conn.commit()
    conn.close()

def update_session(user_ip, user_agent):
    """Update or create session"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if session exists
    cursor.execute('SELECT id FROM sessions WHERE user_ip = ?', (user_ip,))
    existing = cursor.fetchone()
    
    if existing:
        cursor.execute('''
            UPDATE sessions SET last_active = CURRENT_TIMESTAMP, user_agent = ?
            WHERE user_ip = ?
        ''', (user_agent, user_ip))
    else:
        cursor.execute('''
            INSERT INTO sessions (user_ip, user_agent)
            VALUES (?, ?)
        ''', (user_ip, user_agent))
    
    conn.commit()
    conn.close()

def get_stats():
    """Get dashboard statistics"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Total uploads
    cursor.execute('SELECT COUNT(*) FROM uploads')
    total_uploads = cursor.fetchone()[0]
    
    # Successful uploads
    cursor.execute('SELECT COUNT(*) FROM uploads WHERE status = "success"')
    successful_uploads = cursor.fetchone()[0]
    
    # Failed uploads
    cursor.execute('SELECT COUNT(*) FROM uploads WHERE status = "failed"')
    failed_uploads = cursor.fetchone()[0]
    
    # Active users (last 5 minutes)
    cursor.execute('''
        SELECT COUNT(DISTINCT user_ip) FROM sessions
        WHERE datetime(last_active) > datetime('now', '-5 minutes')
    ''')
    active_users = cursor.fetchone()[0]
    
    # Recent uploads
    cursor.execute('''
        SELECT id, title, status, timestamp, duration, user_ip, share_url, cookie_user
        FROM uploads
        ORDER BY timestamp DESC
        LIMIT 50
    ''')
    recent_uploads = cursor.fetchall()
    
    # Uploads by hour (last 24h)
    cursor.execute('''
        SELECT strftime('%H', timestamp) as hour, COUNT(*) as count
        FROM uploads
        WHERE datetime(timestamp) > datetime('now', '-24 hours')
        GROUP BY hour
        ORDER BY hour
    ''')
    hourly_stats = cursor.fetchall()
    
    conn.close()
    
    return {
        'total_uploads': total_uploads,
        'successful_uploads': successful_uploads,
        'failed_uploads': failed_uploads,
        'active_users': active_users,
        'recent_uploads': recent_uploads,
        'hourly_stats': hourly_stats
    }

def get_all_uploads():
    """Get all uploads from database"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT id, title, status, timestamp, duration, user_ip, share_url, cookie_user
        FROM uploads
        ORDER BY timestamp DESC
    ''')
    all_uploads = cursor.fetchall()
    
    conn.close()
    
    return all_uploads

def delete_uploads(upload_ids):
    """Delete uploads by IDs"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Delete multiple uploads
    placeholders = ','.join('?' * len(upload_ids))
    cursor.execute(f'DELETE FROM uploads WHERE id IN ({placeholders})', upload_ids)
    
    deleted_count = cursor.rowcount
    conn.commit()
    conn.close()
    
    return deleted_count

# Initialize database on import
init_db()
