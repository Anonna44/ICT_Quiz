ICT QUIZ - ADVANCED FLASK EXAMINATION SYSTEM
=============================================

FEATURES
- Separate student and teacher accounts with password hashing.
- Student profile: Student ID, department, course, level and term.
- Teacher dashboard / admin-style course dashboard.
- MCQ and written questions in one question bank.
- Random question selection (up to 20 questions).
- Configurable exam duration from student dashboard.
- Automatic MCQ marking with 0.25 negative marking per wrong answer.
- Written answers saved for teacher evaluation; teacher can award marks.
- Automatic score and percentage update after written evaluation.
- Student attempt history, class analytics and ranking.
- PDF result download.
- Teacher can add, edit and delete questions and add courses.

REQUIREMENTS
- Python 3.10 or newer
- Flask
- ReportLab

WINDOWS SETUP (PowerShell)
1. Extract the ZIP file.
2. Open PowerShell in the extracted "ICT Quiz" folder.
3. Run:
   py -m pip install -r requirements.txt
4. Run:
   py app.py
5. Open http://127.0.0.1:5000 in your browser.

FIRST USE
- Create a student account from Student Register.
- Student login uses email and password.
- Teacher registration is available from the Teacher Register page.
- After teacher login, select a department and course to manage questions.
- The project starts with sample ICT MCQ and written questions.
- Students choose Student ID, department, course, level and term after login.

IMPORTANT NOTES
- Data is stored in JSON files inside the data folder. Keep backups of that folder.
- This is a local academic/demo project. Before public deployment, set a strong SECRET_KEY,
  use a production WSGI server, add CSRF protection, database transactions and HTTPS.
- The negative-mark value is configured in app.py as NEGATIVE_MARK = 0.25.
- Written questions are not auto-graded; teachers review them from the results table.
- Teacher registration is open for demonstration. For a real institution, disable public
  teacher registration and create teacher accounts through an administrator.
