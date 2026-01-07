from flask import Flask
import sqlite3
import os
import random
import time
from datetime import datetime
from flask import request, session, redirect, url_for, render_template_string, g, flash

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET') or 'dev_secret_change_me'

# Database file path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'leaderboard.db')

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    cur = db.cursor()
    cur.execute('''
    CREATE TABLE IF NOT EXISTS leaderboard (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        attempts INTEGER NOT NULL,
        elapsed REAL NOT NULL,
        created_at TEXT NOT NULL
    )
    ''')
    db.commit()


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()


HTML_BASE = """
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width,initial-scale=1" />
    <title>Guess the Number</title>
    <script src="https://cdn.tailwindcss.com"></script>
  </head>
  <body class="bg-gray-100 min-h-screen flex items-center justify-center">
    <div class="w-full max-w-xl mx-auto p-6">
      <div class="bg-white shadow rounded-lg p-6">
        <h1 class="text-2xl font-bold mb-4">Guess the Number</h1>
        {% with messages = get_flashed_messages() %}
          {% if messages %}
            <div class="mb-4">
              {% for m in messages %}
                <div class="text-sm text-red-600">{{ m }}</div>
              {% endfor %}
            </div>
          {% endif %}
        {% endwith %}
        {{ body | safe }}
      </div>
      <p class="text-center text-sm text-gray-500 mt-4">Built with Flask • Tailwind CSS</p>
    </div>
  </body>
</html>
"""


def render_page(body, **ctx):
    return render_template_string(HTML_BASE, body=body, **ctx)


@app.route('/', methods=['GET', 'POST'])
def index():
    init_db()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            flash('Please enter your name to start.')
            return redirect(url_for('index'))
        # start game
        session['name'] = name
        session['target'] = random.randint(1, 100)
        session['attempts'] = 0
        session['start_time'] = time.time()
        return redirect(url_for('play'))

    body = '''
    <form method="post" class="space-y-4">
      <div>
        <label class="block text-sm font-medium text-gray-700">Your name</label>
        <input name="name" required class="mt-1 block w-full rounded-md border-gray-300 shadow-sm" />
      </div>
      <div class="flex gap-2">
        <button class="px-4 py-2 bg-blue-600 text-white rounded">Start Game</button>
        <a href="/leaderboard" class="px-4 py-2 border rounded text-sm">View Leaderboard</a>
      </div>
    </form>
    '''
    return render_page(body)


@app.route('/play', methods=['GET', 'POST'])
def play():
    if 'target' not in session:
        return redirect(url_for('index'))

    message = ''
    hint = ''
    if request.method == 'POST':
        try:
            guess = int(request.form.get('guess', ''))
        except ValueError:
            flash('Please enter a valid number between 1 and 100.')
            return redirect(url_for('play'))
        session['attempts'] = session.get('attempts', 0) + 1
        target = session['target']
        if guess == target:
            elapsed = time.time() - session.get('start_time', time.time())
            name = session.get('name', 'Anonymous')
            db = get_db()
            db.execute('INSERT INTO leaderboard (name, attempts, elapsed, created_at) VALUES (?,?,?,?)',
                       (name, session['attempts'], elapsed, datetime.utcnow().isoformat()))
            db.commit()
            body = f"""
            <div class=\"space-y-4\">
              <p class=\"text-green-600\">Congratulations, {session.get('name')}! You guessed it in {session['attempts']} attempts.</p>
              <p>Time: {elapsed:.2f} seconds</p>
              <div class=\"flex gap-2\">
                <a href=\"/leaderboard\" class=\"px-4 py-2 bg-indigo-600 text-white rounded\">Leaderboard</a>
                <a href=\"/reset\" class=\"px-4 py-2 border rounded\">Play Again</a>
              </div>
            </div>
            """
            return render_page(body)
        elif guess < target:
            hint = 'Too low'
        else:
            hint = 'Too high'

    attempts = session.get('attempts', 0)
    body = f'''
    <div class="space-y-4">
      <p class="text-sm text-gray-600">Player: <strong>{session.get('name','Anonymous')}</strong></p>
      <p class="text-sm text-gray-600">Attempts: <strong>{attempts}</strong></p>
      <form method="post" class="flex gap-2">
        <input name="guess" type="number" min="1" max="100" required class="rounded-md border-gray-300 p-2" placeholder="Enter 1-100" />
        <button class="px-4 py-2 bg-blue-600 text-white rounded">Guess</button>
      </form>
      <div class="text-sm text-red-600">{hint}</div>
      <div class="flex gap-2">
        <a href="/reset" class="px-3 py-1 border rounded text-sm">Reset Game</a>
        <a href="/leaderboard" class="px-3 py-1 border rounded text-sm">Leaderboard</a>
      </div>
    </div>
    '''
    return render_page(body)


@app.route('/leaderboard')
def leaderboard():
    init_db()
    db = get_db()
    cur = db.execute('SELECT name, attempts, elapsed, created_at FROM leaderboard ORDER BY attempts ASC, elapsed ASC LIMIT 20')
    rows = cur.fetchall()
    rows_html = ''
    if not rows:
        rows_html = '<p class="text-sm text-gray-600">No scores yet. Be the first!</p>'
    else:
        rows_html = '<table class="min-w-full text-sm"><thead><tr class="text-left"><th>Name</th><th>Attempts</th><th>Time (s)</th><th>Date</th></tr></thead><tbody>'
        for r in rows:
            rows_html += f'<tr class="border-t"><td class="py-2">{r["name"]}</td><td>{r["attempts"]}</td><td>{r["elapsed"]:.2f}</td><td>{r["created_at"][:19]}</td></tr>'
        rows_html += '</tbody></table>'

    body = f'''
    <div class="space-y-4">
      <div class="flex justify-between items-center">
        <h2 class="text-lg font-medium">Leaderboard</h2>
        <div>
          <a href="/" class="px-3 py-1 border rounded text-sm">Home</a>
          <a href="/reset" class="px-3 py-1 border rounded text-sm">Reset</a>
        </div>
      </div>
      {rows_html}
    </div>
    '''
    return render_page(body)


@app.route('/reset')
def reset():
    session.pop('target', None)
    session.pop('attempts', None)
    session.pop('start_time', None)
    # keep name so player can restart quickly
    return redirect(url_for('index'))


if __name__ == '__main__':
    # Ensure DB exists before start
    if not os.path.exists(DB_PATH):
        # create DB file by initializing app context
        with app.app_context():
            init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
