from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
import sqlite3
from datetime import datetime

app = Flask(__name__)
socketio = SocketIO(app)

# Dictionary untuk melacak siapa saja yang sedang buka web {socket_id: nama}
online_users = {}

def init_db():
    conn = sqlite3.connect('chat.db')
    # Membuat tabel versi 2 yang ada kolom 'time' (Jam)
    conn.execute('CREATE TABLE IF NOT EXISTS messages_v2 (id INTEGER PRIMARY KEY, name TEXT, message TEXT, time TEXT)')
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def index():
    conn = sqlite3.connect('chat.db')
    messages = conn.execute('SELECT name, message, time FROM messages_v2 ORDER BY id DESC LIMIT 50').fetchall()
    conn.close()
    return render_template('index.html', messages=messages[::-1])

# FITUR: Menangkap user yang baru bergabung
@socketio.on('join')
def handle_join(data):
    online_users[request.sid] = data['name']
    # Kirim daftar nama unik yang sedang online ke semua orang
    emit('online_users_update', list(set(online_users.values())), broadcast=True)

# FITUR: Menangkap user yang keluar/tutup web
@socketio.on('disconnect')
def handle_disconnect():
    if request.sid in online_users:
        del online_users[request.sid]
        emit('online_users_update', list(set(online_users.values())), broadcast=True)

# FITUR: Sinyal sedang mengetik
@socketio.on('typing')
def handle_typing(data):
    # Kirim ke semua orang KECUALI yang sedang mengetik
    emit('user_typing', {'name': data['name']}, broadcast=True, include_self=False)

@socketio.on('send_message')
def handle_message(data):
    now = datetime.now().strftime("%H:%M") # Ambil jam sekarang (Misal: 19:20)
    data['time'] = now
    
    conn = sqlite3.connect('chat.db')
    conn.execute('INSERT INTO messages_v2 (name, message, time) VALUES (?, ?, ?)', (data['name'], data['message'], now))
    conn.commit()
    conn.close()
    
    emit('receive_message', data, broadcast=True)

@socketio.on('admin_rename')
def handle_rename(data):
    if data.get('key') == 'superadmin123':
        now = datetime.now().strftime("%H:%M")
        emit('force_rename', {'old_name': data['old_name'], 'new_name': data['new_name']}, broadcast=True)
        
        system_msg = f"📢 Admin mengubah nama '{data['old_name']}' menjadi '{data['new_name']}'"
        conn = sqlite3.connect('chat.db')
        conn.execute('INSERT INTO messages_v2 (name, message, time) VALUES (?, ?, ?)', ('SISTEM', system_msg, now))
        conn.commit()
        conn.close()
        
        emit('receive_message', {'name': 'SISTEM', 'message': system_msg, 'time': now}, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', debug=True)