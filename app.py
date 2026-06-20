import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "my_secret_key"

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            roll_number TEXT PRIMARY KEY,
            name TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS grades (
            roll_number TEXT,
            subject TEXT,
            score REAL,
            PRIMARY KEY (roll_number, subject),
            FOREIGN KEY (roll_number) REFERENCES students (roll_number)
        )
    ''')
    conn.commit()
    conn.close()

# --- OOP DESIGN ---
class Student:
    def __init__(self, name, roll_number, grades=None):
        self.name = name
        self.roll_number = roll_number
        self.grades = grades if grades is not None else {}

    def calculate_average(self):
        if not self.grades:
            return 0.0
        return round(sum(self.grades.values()) / len(self.grades), 2)

# --- TRACKER ACTIONS ---
class StudentTracker:
    def get_db(self):
        conn = sqlite3.connect('database.db')
        conn.row_factory = sqlite3.Row
        return conn

    def add_student(self, name, roll_number):
        conn = self.get_db()
        existing = conn.execute('SELECT 1 FROM students WHERE roll_number = ?', (roll_number,)).fetchone()
        if existing:
            conn.close()
            return False, "Roll number already exists!"
        
        conn.execute('INSERT INTO students (name, roll_number) VALUES (?, ?)', (name, roll_number))
        conn.commit()
        conn.close()
        return True, "Student added successfully!"

    def add_grade(self, roll_number, subject, score):
        if not (0 <= score <= 100):
            return False, "Grade must be between 0 and 100."

        conn = self.get_db()
        student = conn.execute('SELECT 1 FROM students WHERE roll_number = ?', (roll_number,)).fetchone()
        if not student:
            conn.close()
            return False, "Student not found."

        conn.execute('''
            INSERT INTO grades (roll_number, subject, score) VALUES (?, ?, ?)
            ON CONFLICT(roll_number, subject) DO UPDATE SET score = excluded.score
        ''', (roll_number, subject, score))
        conn.commit()
        conn.close()
        return True, "Grade updated successfully!"

    def get_summary(self):
        conn = self.get_db()
        rows = conn.execute('SELECT * FROM students').fetchall()
        summary = []
        for r in rows:
            g_rows = conn.execute('SELECT subject, score FROM grades WHERE roll_number = ?', (r['roll_number'],)).fetchall()
            grades = {g['subject']: g['score'] for g in g_rows}
            s = Student(r['name'], r['roll_number'], grades)
            summary.append({'name': s.name, 'roll_number': s.roll_number, 'average': s.calculate_average()})
        conn.close()
        return summary

    def get_details(self, roll_number):
        conn = self.get_db()
        r = conn.execute('SELECT * FROM students WHERE roll_number = ?', (roll_number,)).fetchone()
        if not r:
            conn.close()
            return None
        g_rows = conn.execute('SELECT subject, score FROM grades WHERE roll_number = ?', (roll_number,)).fetchall()
        grades = {g['subject']: g['score'] for g in g_rows}
        conn.close()
        return Student(r['name'], r['roll_number'], grades)

    def get_topper(self, subject):
        conn = self.get_db()
        row = conn.execute('''
            SELECT name, score FROM grades JOIN students ON grades.roll_number = students.roll_number
            WHERE LOWER(subject) = LOWER(?) ORDER BY score DESC LIMIT 1
        ''', (subject,)).fetchone()
        conn.close()
        return row

tracker = StudentTracker()

# --- WEB APPS / FLASK ROUTES ---
@app.route('/')
def index():
    sub = request.args.get('subject', '').strip()
    stats = None
    if sub:
        topper = tracker.get_topper(sub)
        stats = {'subject': sub, 'topper': topper['name'] if topper else "None", 'score': topper['score'] if topper else "N/A"}
    return render_template('index.html', students=tracker.get_summary(), stats=stats)

@app.route('/add_student', methods=['GET', 'POST'])
def add_student():
    if request.method == 'POST':
        ok, msg = tracker.add_student(request.form['name'], request.form['roll_number'])
        flash(msg, "success" if ok else "danger")
        if ok: return redirect(url_for('index'))
    return render_template('add_student.html')

@app.route('/add_grade', methods=['GET', 'POST'])
def add_grade():
    if request.method == 'POST':
        try:
            ok, msg = tracker.add_grade(request.form['roll_number'], request.form['subject'], float(request.form['score']))
            flash(msg, "success" if ok else "danger")
            if ok: return redirect(url_for('index'))
        except ValueError:
            flash("Invalid score value.", "danger")
    return render_template('add_grade.html')

@app.route('/student/<roll_number>')
def view_student(roll_number):
    s = tracker.get_details(roll_number)
    if not s:
        flash("Student not found", "danger")
        return redirect(url_for('index'))
    return render_template('view_student.html', student=s)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)