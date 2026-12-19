import os
import time
import threading
import html
import json
import requests
from flask import Flask

TOKEN = os.getenv('9101331233:AAE8Lz79vmlOluhEsueBUHbvWpdjAkD5iWI', '')
ADMIN_ID = int(os.getenv('7679528094', '0'))
PORT = int(os.getenv('PORT', '10000'))
BASE = f'https://api.telegram.org/bot{TOKEN}'
START = time.monotonic()
app = Flask(__name__)
projects = {}
menus = {}

@app.get('/')
@app.get('/health')
def health():
    return {'status': 'online', 'uptime': int(time.monotonic()-START)}

def api(method, **data):
    r = requests.post(f'{BASE}/{method}', json=data, timeout=45)
    r.raise_for_status()
    result = r.json()
    if not result.get('ok'):
        raise RuntimeError('Telegram request failed')
    return result['result']

def send(chat, text, keyboard=None):
    data = dict(chat_id=chat, text=text, parse_mode='HTML')
    if keyboard:
        data['reply_markup'] = keyboard
    return api('sendMessage', **data)

def remove(chat, mid):
    try:
        api('deleteMessage', chat_id=chat, message_id=mid)
    except Exception:
        pass

def keyboard(uid):
    rows = [['📊 Statistics', '🌐 Server Info'], ['📂 Projects', '⚡ Speed Test'], ['📞 Support', '🏠 Main Menu']]
    if uid == ADMIN_ID:
        rows.append(['👑 Admin Panel'])
    return {'keyboard': [[{'text': b} for b in row] for row in rows], 'resize_keyboard': True}

def panel(chat, uid, text):
    previous = menus.get(chat)
    msg = send(chat, text, keyboard(uid))
    menus[chat] = msg['message_id']
    if previous:
        remove(chat, previous)

def loading(chat, task):
    msg = send(chat, '⚡ Processing…')
    mid = msg['message_id']
    try:
        for frame in ['◐ Processing…', '◓ Processing…']:
            time.sleep(0.8)
            try:
                api('editMessageText', chat_id=chat, message_id=mid, text=frame)
            except Exception:
                pass
        return task()
    finally:
        remove(chat, mid)

def handle(msg):
    chat = msg['chat']['id']
    uid = msg.get('from', {}).get('id')
    if msg['chat']['type'] != 'private':
        return
    text = msg.get('text', '').strip()
    name = html.escape(msg.get('from', {}).get('first_name', 'User'))
    header = '<b>✦ CYBERCODE STUDIO ✦</b>\n━━━━━━━━━━━━━━━━━━━━\n\n'
    if text in ('/start', '🏠 Main Menu'):
        body = f'Welcome, <b>{name}</b>!\n\n🟢 Server: Online\n👤 Role: {"Owner" if uid == ADMIN_ID else "Member"}\n\nSelect a service below.'
    elif text in ('📊 Statistics', '🌐 Server Info'):
        body = f'<b>System overview</b>\n\nStatus: Online\nUptime: {int(time.monotonic()-START)} seconds\nMode: Project catalog'
    elif text == '⚡ Speed Test':
        def measure():
            start = time.monotonic()
            api('getMe')
            return int((time.monotonic()-start)*1000)
        latency = loading(chat, measure)
        body = f'<b>Telegram API latency</b>\n\n⚡ {latency} ms'
    elif text == '📂 Projects':
        body = '<b>Project catalog</b>\n\n' + ('\n'.join(html.escape(p) for p in projects) or 'No projects registered.')
    elif text == '👑 Admin Panel' and uid == ADMIN_ID:
        body = '<b>Owner console</b>\n\n/addproject NAME — register a project name\n/removeproject NAME — remove a project name\n\nCatalog is temporary; no code is executed.'
    elif text.startswith('/addproject ') and uid == ADMIN_ID:
        project = text.split(' ',1)[1].strip()[:80]
        if project:
            projects[project] = True
        body = '✓ Project registered.'
    elif text.startswith('/removeproject ') and uid == ADMIN_ID:
        projects.pop(text.split(' ',1)[1].strip(), None)
        body = '✓ Catalog updated.'
    elif text == '📞 Support':
        body = 'Contact the service owner for assistance.'
    else:
        body = 'Select an available menu option.'
    panel(chat, uid, header + body)

def main():
    if not TOKEN or not ADMIN_ID:
        raise SystemExit('Set BOT_TOKEN and ADMIN_ID in environment variables.')
    threading.Thread(target=lambda: app.run(host='0.0.0.0', port=PORT, use_reloader=False), daemon=True).start()
    offset = 0
    while True:
        try:
            for update in api('getUpdates', offset=offset, timeout=30, allowed_updates=['message']):
                offset = update['update_id'] + 1
                try:
                    handle(update['message'])
                except Exception:
                    print('Message processing failed', flush=True)
        except Exception:
            print('Polling interrupted; retrying', flush=True)
            time.sleep(5)

if __name__ == '__main__':
    main()
