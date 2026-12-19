import os
import sys
import time
import threading
import subprocess
from pathlib import Path
from html import escape
import telebot
from telebot import types
from flask import Flask

TOKEN = os.environ.get('9101331233:AAE8Lz79vmlOluhEsueBUHbvWpdjAkD5iWI', '')
ADMIN = int(os.environ.get('7679528094', '0'))
if not TOKEN or not ADMIN:
    raise SystemExit('Set BOT_TOKEN and ADMIN_ID in environment variables.')
bot = telebot.TeleBot(TOKEN, threaded=False)
app = Flask(__name__)
ROOT = Path(__file__).resolve().parent
# Explicit, reviewed project allowlist. Never populated from Telegram uploads.
PROJECTS = {'demo': ROOT / 'projects' / 'demo.py'}
processes = {}
logs = ROOT / 'logs'
logs.mkdir(exist_ok=True)

@app.get('/')
@app.get('/health')
def health():
    return {'status': 'online'}

def allowed(user, chat):
    return user == ADMIN and chat == ADMIN

def running(key):
    p = processes.get(key)
    return p is not None and p.poll() is None

def stop(key):
    if running(key):
        p = processes[key]
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()

def start_project(key):
    if running(key):
        return
    # Do not pass management credentials to child processes.
    env = {k: os.environ[k] for k in ('PATH', 'LANG', 'TZ') if k in os.environ}
    env['PYTHONUNBUFFERED'] = '1'
    with (logs / (key + '.log')).open('ab') as output:
        processes[key] = subprocess.Popen([sys.executable, '-u', str(PROJECTS[key])], cwd=PROJECTS[key].parent, env=env, stdout=output, stderr=subprocess.STDOUT)

def panel(key):
    menu = types.InlineKeyboardMarkup()
    def button(label, action):
        return types.InlineKeyboardButton(label, callback_data=f'{action}:{key}')
    menu.row(button('▶ Start', 'start'), button('■ Stop', 'stop'))
    menu.row(button('🔄 Restart', 'restart'), button('📜 Logs', 'logs'))
    menu.add(button('↻ Refresh', 'view'))
    return menu

def show(chat, key, message_id=None):
    text = f'<b>✦ CYBERCODE STUDIO</b>\n━━━━━━━━━━━━━━━━━━\nProject: {escape(key)}\nStatus: '+ ('🟢 Running' if running(key) else '⚪ Stopped')
    if message_id:
        try:
            bot.edit_message_text(text, chat, message_id, parse_mode='HTML', reply_markup=panel(key))
            return
        except telebot.apihelper.ApiTelegramException as e:
            if 'message is not modified' in str(e):
                return
            raise
    bot.send_message(chat, text, parse_mode='HTML', reply_markup=panel(key))

@bot.message_handler(commands=['start', 'projects'])
def welcome(m):
    if not allowed(m.from_user.id, m.chat.id):
        return
    menu = types.InlineKeyboardMarkup()
    for key in PROJECTS:
        menu.add(types.InlineKeyboardButton('☁ '+key, callback_data='view:'+key))
    bot.send_message(m.chat.id, '<b>✦ CYBERCODE STUDIO ✦</b>\nCloud Hosting Manager\n━━━━━━━━━━━━━━━━━━\nOwner access · Select a trusted project.', parse_mode='HTML', reply_markup=menu)

@bot.callback_query_handler(func=lambda c: True)
def callback(c):
    if not c.message or not allowed(c.from_user.id, c.message.chat.id):
        bot.answer_callback_query(c.id, 'Access denied')
        return
    action, _, key = (c.data or '').partition(':')
    if key not in PROJECTS or action not in ('view','start','stop','restart','logs'):
        bot.answer_callback_query(c.id, 'Invalid project')
        return
    bot.answer_callback_query(c.id)
    chat = c.message.chat.id
    if action == 'view':
        show(chat, key, c.message.message_id)
        return
    if action == 'logs':
        path = logs / (key + '.log')
        content = 'No logs yet.'
        if path.exists():
            with path.open('rb') as f:
                f.seek(max(0, path.stat().st_size - 1800))
                content = f.read().decode('utf-8', errors='replace') or 'No logs yet.'
        bot.send_message(chat, content)
        return
    temp = bot.send_message(chat, '◐ Processing request…')
    try:
        bot.edit_message_text('◓ Applying operation…', chat, temp.message_id)
        if action in ('stop','restart'):
            stop(key)
        if action in ('start','restart'):
            start_project(key)
        time.sleep(0.4)
        show(chat, key, c.message.message_id)
    except Exception:
        bot.send_message(chat, 'Operation failed. Check server logs.')
    finally:
        try:
            bot.delete_message(chat, temp.message_id)
        except Exception:
            pass

if __name__ == '__main__':
    threading.Thread(target=lambda: app.run(host='0.0.0.0', port=int(os.getenv('PORT','10000')), use_reloader=False), daemon=True).start()
    try:
        bot.infinity_polling(timeout=30, long_polling_timeout=25)
    finally:
        for key in PROJECTS:
            stop(key)
