ICT Quiz

Bangladesh Army University of Science and Technology

Features
- Student registration and login
- Teacher registration and login
- Multiple departments and multiple courses
- Course title + course code management
- Teacher can add, edit, delete questions
- Teacher can delete all questions for a selected course
- Teacher can add new departments/courses
- Teacher can delete a course, its questions, and its saved results
- Students can select question count and exam time
- Randomized MCQ exam
- Automatic score and percentage
- Negative marking for wrong MCQ answers
- Student answer review after the exam
- Downloadable PDF result containing exam information and, for newly taken exams, each question, student's answer, correct answer, and status
- BAUST logo and green university name on the home page

Run locally
1. Open this folder in VS Code.
2. Open Terminal in the project folder.
3. Install packages:
   pip install -r requirements.txt
4. Start the app:
   python app.py
5. Open http://127.0.0.1:5000

For deployment with Render/Gunicorn, use the existing requirements.txt and start command:
   gunicorn app:app


NEW: Word Question Import
- Teacher can select a course and click "Import Word Questions".
- Upload a .docx Word file.
- Questions are automatically added to the currently selected course.
- Supported Word table columns: Question, Option A, Option B, Option C, Option D, Answer, Marks.
- Answer can be A/B/C/D, 1/2/3/4, or the exact option text.
- A simple paragraph format is also supported:
  Question 1: ...
  A. ...
  B. ...
  C. ...
  D. ...
  Answer: B
  Marks: 1
- Duplicate question text is skipped automatically.
