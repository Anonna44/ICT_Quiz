from flask import Flask, render_template, request, redirect, url_for, session, make_response, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime
import json, os, random, secrets, io, csv, re

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
USERS_FILE = os.path.join(DATA_DIR, "users.json")
QUESTIONS_FILE = os.path.join(DATA_DIR, "questions.json")
RESULTS_FILE = os.path.join(DATA_DIR, "results.json")
COURSES_FILE = os.path.join(DATA_DIR, "courses.json")
DEFAULT_SECONDS = 600
NEGATIVE_MARK = 0.25

def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f: return json.load(f)
    except (OSError, json.JSONDecodeError): return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f: json.dump(data, f, indent=2, ensure_ascii=False)

def load_users(): return load_json(USERS_FILE, [])
def load_questions(): return load_json(QUESTIONS_FILE, [])
def load_results(): return load_json(RESULTS_FILE, [])
def load_courses():
    data = load_json(COURSES_FILE, {})
    fixed = {}
    for dept, items in data.items():
        fixed[dept] = [x if isinstance(x, dict) else {"name": x, "code": f"{dept[:3].upper()}-{i:03d}"} for i,x in enumerate(items,1)]
    if fixed != data: save_json(COURSES_FILE, fixed)
    return fixed

def course_info(dept, name):
    return next((c for c in load_courses().get(dept, []) if c["name"] == name), None)

def course_questions(dept, course):
    return [q for q in load_questions() if q.get("department")==dept and q.get("course")==course]

def logged(role=None):
    return session.get("role") is not None and (role is None or session.get("role")==role)

def role_required(role):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            if not logged(role): return redirect(url_for("login" if role=="student" else "teacher_login"))
            return fn(*a, **kw)
        return wrapper
    return deco

def current_user():
    return next((u for u in load_users() if u.get("email")==session.get("email")), {})

def save_current_user(changes):
    users=load_users()
    for u in users:
        if u.get("email")==session.get("email"): u.update(changes); break
    save_json(USERS_FILE, users)
    for k,v in changes.items(): session[k]=v

def register(role):
    email=request.form.get("email","").strip().lower()
    username=request.form.get("username","").strip()
    password=request.form.get("password","")
    if not email or not username or len(password)<6: return None, "Enter valid details. Password must be at least 6 characters."
    if password != request.form.get("confirm_password",""): return None, "Passwords do not match."
    users=load_users()
    if any(u.get("email","").lower()==email for u in users): return None, "Email already registered."
    if any(u.get("username","").lower()==username.lower() and u.get("role")==role for u in users): return None, "Username already exists."
    user={"role":role,"email":email,"username":username,"password":generate_password_hash(password),
          "student_id":request.form.get("student_id","").strip(),"department":"","course":"","level":"","term":""}
    users.append(user); save_json(USERS_FILE,users)
    return user,None

def sign_in(role):
    email=request.form.get("email","").strip().lower()
    username=request.form.get("username","").strip().lower()
    password=request.form.get("password","")
    user=next((u for u in load_users() if u.get("role")==role and
               (u.get("email","").lower()==email or (username and u.get("username","").lower()==username))),None)
    if user and check_password_hash(user.get("password",""),password):
        session.clear()
        for k in ("role","email","username","student_id","department","course","level","term"): session[k]=user.get(k,"")
        return user
    return None

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/login-choice")
def login_choice():
    return render_template("login_choice.html")

@app.route("/register-choice")
def register_choice():
    return render_template("register_choice.html")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        u=sign_in("student")
        if u: return redirect(url_for("student_courses"))
        return render_template("login.html",error="Invalid student email or password.")
    return render_template("login.html",error=None)

@app.route("/student-register",methods=["GET","POST"])
def student_register():
    if request.method=="POST":
        u,e=register("student")
        if e: return render_template("student_register.html",error=e)
        sign_in_user(u); return redirect(url_for("student_courses"))
    return render_template("student_register.html",error=None)

def sign_in_user(u):
    session.clear()
    for k in ("role","email","username","student_id","department","course","level","term"): session[k]=u.get(k,"")

@app.route("/teacher-login",methods=["GET","POST"])
def teacher_login():
    if request.method=="POST":
        u=sign_in("teacher")
        if u: return redirect(url_for("teacher_courses"))
        return render_template("teacher_login.html",error="Invalid teacher credentials.")
    return render_template("teacher_login.html",error=None)

@app.route("/teacher-register",methods=["GET","POST"])
def teacher_register():
    if request.method=="POST":
        u,e=register("teacher")
        if e: return render_template("teacher_register.html",error=e)
        sign_in_user(u); return redirect(url_for("teacher_courses"))
    return render_template("teacher_register.html",error=None)

@app.route("/student-courses",methods=["GET","POST"])
@role_required("student")
def student_courses():
    courses=load_courses()
    if request.method=="POST":
        dept=request.form.get("department",""); course=request.form.get("course","")
        info=course_info(dept,course)
        student_id=request.form.get("student_id","").strip()
        level=request.form.get("level","").strip(); term=request.form.get("term","").strip()
        if not info or not student_id or not level or not term:
            return render_template("course_select.html",role="student",departments=list(courses),courses=courses,error="Complete Student ID, department, course, level and term.")
        save_current_user({"student_id":student_id,"department":dept,"course":course,"level":level,"term":term})
        return redirect(url_for("student_dashboard"))
    return render_template("course_select.html",role="student",departments=list(courses),courses=courses,error=None)

@app.route("/student-dashboard")
@role_required("student")
def student_dashboard():
    attempts=[r for r in load_results() if r.get("student_email")==session["email"]]
    return render_template("student_dashboard.html",attempts=attempts)

@app.route("/quiz",methods=["GET","POST"])
@role_required("student")
def quiz():
    dept,course=session.get("department"),session.get("course")
    if not dept or not course: return redirect(url_for("student_courses"))
    if request.method=="GET":
        allq=course_questions(dept,course)
        if not allq: return render_template("empty_course.html",department=dept,course=course,course_code=(course_info(dept,course) or {}).get("code",""),back_url=url_for("student_courses"))
        count=min(len(allq),max(1,min(int(request.args.get("count",min(10,len(allq)))),20)))
        selected=random.sample(allq,count)
        session["active_exam"]={"questions":selected,"started":datetime.now().timestamp(),"seconds":int(request.args.get("minutes",10))*60}
        return render_template("quiz.html",questions=selected,quiz_seconds=int(request.args.get("minutes",10))*60,
             username=session.get("username"),department=dept,course=course,course_code=(course_info(dept,course) or {}).get("code",""),
             student_id=session.get("student_id"),level=session.get("level"),term=session.get("term"),negative_mark=NEGATIVE_MARK)
    exam=session.get("active_exam")
    if not exam: return redirect(url_for("student_dashboard"))
    questions=exam["questions"]; answers=[]; score=0; correct=wrong=0; written=[]
    for i,q in enumerate(questions):
        ans=request.form.get(f"q{i}","").strip()
        answers.append(ans)
        if q.get("type","mcq")=="written":
            written.append({"question_id":q.get("id"),"question":q["question"],"answer":ans,"marks":float(q.get("marks",1))})
        elif ans:
            if ans==q.get("answer"): score+=float(q.get("marks",1)); correct+=1
            else: score-=NEGATIVE_MARK*float(q.get("marks",1)); wrong+=1
    total=sum(float(q.get("marks",1)) for q in questions)
    score=max(0,score)
    percentage=round(score/total*100,2) if total else 0
    result={"result_id":secrets.token_hex(8),"student_email":session["email"],"student_username":session["username"],"student_id":session.get("student_id"),
      "department":dept,"course":course,"course_code":(course_info(dept,course) or {}).get("code",""),
      "level":session.get("level"),"term":session.get("term"),"score":round(score,2),"total":total,
      "percentage":percentage,"correct":correct,"wrong":wrong,"written":written,"written_score":None,
      "question_snapshot":questions,"answers":answers,
      "date":datetime.now().strftime("%Y-%m-%d %H:%M")}
    results=load_results(); results.append(result); save_json(RESULTS_FILE,results)
    session["last_result"]=result; session["last_questions"]=questions; session["last_answers"]=answers
    session.pop("active_exam",None)
    return redirect(url_for("result"))

@app.route("/result")
@role_required("student")
def result():
    r=session.get("last_result")
    if not r: return redirect(url_for("student_dashboard"))
    return render_template("result.html",username=session["username"],department=r["department"],course=r["course"],
      course_code=r["course_code"],questions=session.get("last_questions",[]),answers=session.get("last_answers",[]),
      score=r["score"],total=r["total"],percentage=r["percentage"],correct=r["correct"],wrong=r["wrong"],student_id=r.get("student_id"))

@app.route("/result/pdf")
@role_required("student")
def result_pdf():
    r=session.get("last_result")
    questions=session.get("last_questions",[])
    answers=session.get("last_answers",[])
    if not r:
        return redirect(url_for("student_dashboard"))
    return build_result_pdf(r, questions, answers)

@app.route("/result/pdf/<result_id>")
@role_required("student")
def result_pdf_by_id(result_id):
    r=next((x for x in load_results() if x.get("result_id")==result_id and x.get("student_email")==session.get("email")),None)
    if not r:
        return redirect(url_for("student_dashboard"))
    questions=r.get("question_snapshot",[])
    answers=r.get("answers",[])
    return build_result_pdf(r, questions, answers)

def build_result_pdf(r, questions, answers):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    from reportlab.lib.units import mm

    buf=io.BytesIO()
    doc=SimpleDocTemplate(buf, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm, topMargin=16*mm, bottomMargin=16*mm)
    styles=getSampleStyleSheet()
    title_style=ParagraphStyle("Title2", parent=styles["Title"], fontSize=19, leading=23, alignment=TA_CENTER, textColor=colors.HexColor("#16865b"), spaceAfter=6)
    sub_style=ParagraphStyle("Sub", parent=styles["Normal"], fontSize=9.5, leading=13, alignment=TA_CENTER, textColor=colors.HexColor("#667085"))
    q_style=ParagraphStyle("Q", parent=styles["Normal"], fontSize=10, leading=14, spaceAfter=4)
    small_style=ParagraphStyle("Small", parent=styles["Normal"], fontSize=8.5, leading=12)

    story=[]
    logo_path=os.path.join(BASE_DIR,"static","baust-logo.webp")
    if os.path.exists(logo_path):
        try:
            logo=Image(logo_path, width=24*mm, height=24*mm)
            logo.hAlign="CENTER"
            story.append(logo)
            story.append(Spacer(1,3*mm))
        except Exception:
            pass
    story.append(Paragraph("ICT Quiz - Exam Result", title_style))
    story.append(Paragraph("Bangladesh Army University of Science and Technology", sub_style))
    story.append(Spacer(1,5*mm))

    info=[
        ["Student", str(r.get("student_username","")), "Student ID", str(r.get("student_id","") or "")],
        ["Department", str(r.get("department","") or ""), "Course Title", str(r.get("course","") or "")],
        ["Course Code", str(r.get("course_code","") or ""), "Level", str(r.get("level","") or "")],
        ["Term", str(r.get("term","") or ""), "Exam Date", str(r.get("date","") or "")],
        ["Score", f"{r.get('score',0)} / {r.get('total',0)}", "Percentage", f"{r.get('percentage',0)}%"],
        ["Correct", str(r.get("correct",0)), "Wrong", str(r.get("wrong",0))],
    ]
    t=Table(info,colWidths=[28*mm,62*mm,28*mm,62*mm])
    t.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(0,-1),colors.HexColor("#f0f7f3")),
        ("BACKGROUND",(2,0),(2,-1),colors.HexColor("#f0f7f3")),
        ("BOX",(0,0),(-1,-1),0.6,colors.HexColor("#d9e7df")),
        ("INNERGRID",(0,0),(-1,-1),0.4,colors.HexColor("#e5eaf1")),
        ("FONTNAME",(0,0),(-1,-1),"Helvetica"),
        ("FONTNAME",(0,0),(0,-1),"Helvetica-Bold"),
        ("FONTNAME",(2,0),(2,-1),"Helvetica-Bold"),
        ("FONTSIZE",(0,0),(-1,-1),8.5),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),6),
        ("RIGHTPADDING",(0,0),(-1,-1),6),
        ("TOPPADDING",(0,0),(-1,-1),5),
        ("BOTTOMPADDING",(0,0),(-1,-1),5),
    ]))
    story.append(t)
    story.append(Spacer(1,7*mm))

    if questions:
        story.append(Paragraph("Answer Review", styles["Heading2"]))
        for i,q in enumerate(questions):
            user_answer=answers[i] if i < len(answers) else ""
            story.append(Paragraph(f"<b>Q{i+1}. {q.get('question','')}</b>", q_style))
            if q.get("type","mcq")=="written":
                story.append(Paragraph(f"Your answer: {user_answer or 'Not answered'}", small_style))
                story.append(Paragraph("Correct answer: Teacher review required", small_style))
            else:
                story.append(Paragraph(f"Your answer: {user_answer or 'Not answered'}", small_style))
                story.append(Paragraph(f"Correct answer: <b>{q.get('answer','')}</b>", small_style))
                status="Correct" if user_answer==q.get("answer") else "Review"
                story.append(Paragraph(f"Status: {status}", small_style))
            story.append(Spacer(1,3*mm))
    else:
        story.append(Paragraph("Answer review is not available for this older saved attempt.", small_style))

    story.append(Spacer(1,5*mm))
    story.append(Paragraph("Generated by ICT Quiz", sub_style))
    doc.build(story)
    buf.seek(0)
    response=make_response(buf.read())
    response.headers["Content-Type"]="application/pdf"
    response.headers["Content-Disposition"]="attachment; filename=ICT_Quiz_Result.pdf"
    return response

@app.route("/teacher-courses",methods=["GET","POST"])
@role_required("teacher")
def teacher_courses():
    courses=load_courses()
    if request.method=="POST":
        dept=request.form.get("department",""); course=request.form.get("course","")
        if not course_info(dept,course): return render_template("course_select.html",role="teacher",departments=list(courses),courses=courses,error="Select a valid course.")
        session["department"],session["course"]=dept,course
        return redirect(url_for("teacher_dashboard"))
    return render_template("course_select.html",role="teacher",departments=list(courses),courses=courses,error=None)

@app.route("/teacher-dashboard")
@role_required("teacher")
def teacher_dashboard():
    dept,course=session.get("department"),session.get("course")
    if not dept or not course: return redirect(url_for("teacher_courses"))
    qs=course_questions(dept,course)
    rs=[r for r in load_results() if r.get("department")==dept and r.get("course")==course]
    avg=round(sum(float(r.get("percentage",0)) for r in rs)/len(rs),2) if rs else 0
    return render_template("teacher_dashboard.html",username=session["username"],email=session["email"],department=dept,course=course,
      course_code=(course_info(dept,course) or {}).get("code",""),questions=qs,results=rs,departments=list(load_courses()),
      average=avg,ranking=sorted(rs,key=lambda r:float(r.get("percentage",0)),reverse=True))

@app.route("/admin")
@role_required("teacher")
def admin_dashboard():
    return redirect(url_for("teacher_dashboard"))

@app.route("/teacher/add-course",methods=["GET","POST"])
@role_required("teacher")
def teacher_add_course():
    if request.method=="POST":
        dept=request.form.get("department","").strip(); name=request.form.get("course_name","").strip(); code=request.form.get("course_code","").strip().upper()
        data=load_courses()
        if dept and name and code and not any(c["name"].lower()==name.lower() or c["code"].upper()==code for c in data.get(dept,[])):
            data.setdefault(dept,[]).append({"name":name,"code":code}); save_json(COURSES_FILE,data); return redirect(url_for("teacher_courses"))
        return render_template("course_manage.html",error="Check department, course name and unique course code.",departments=list(data),courses=data)
    return render_template("course_manage.html",error=None,departments=list(load_courses()),courses=load_courses())


def parse_word_questions(file_storage):
    """Read MCQ questions from a .docx Word file.

    Supported table format:
    Question | Option A | Option B | Option C | Option D | Answer | Marks

    Supported paragraph format:
    Question 1: ...
    A. ...
    B. ...
    C. ...
    D. ...
    Answer: B
    Marks: 1
    """
    from docx import Document

    filename=(file_storage.filename or "").lower()
    if not filename.endswith(".docx"):
        return [], "Please upload a Microsoft Word .docx file."

    try:
        document=Document(file_storage)
    except Exception:
        return [], "The Word file could not be read. Please upload a valid .docx file."

    parsed=[]

    def clean(value):
        return re.sub(r"\s+", " ", str(value or "")).strip()

    def answer_text(answer, options):
        a=clean(answer)
        if not a:
            return ""
        m=re.match(r"^(?:option\s*)?([A-D])(?:[\).:\-])?$", a, re.I)
        if m:
            return options[ord(m.group(1).upper())-65]
        # Also accept 1/2/3/4
        if a in ("1","2","3","4"):
            return options[int(a)-1]
        return a

    # First read tables. A table is the easiest and most reliable Word format.
    for table in document.tables:
        if not table.rows:
            continue
        rows=[[clean(cell.text) for cell in row.cells] for row in table.rows]
        header=[re.sub(r"[^a-z0-9]", "", x.lower()) for x in rows[0]]
        has_header=any(x in header for x in ("question","questiontext","optiona","a","answer","correctanswer"))
        start=1 if has_header else 0

        def col(*names):
            for n in names:
                if n in header:
                    return header.index(n)
            return None

        qcol=col("question","questiontext","q")
        acol=col("optiona","a")
        bcol=col("optionb","b")
        ccol=col("optionc","c")
        dcol=col("optiond","d")
        anscol=col("answer","correctanswer","correctoption","correct")
        markscol=col("marks","mark")

        if qcol is None and not has_header:
            # Assume the first 6 columns are Question, A, B, C, D, Answer.
            qcol,acol,bcol,ccol,dcol,anscol=0,1,2,3,4,5

        if qcol is None:
            continue

        for row in rows[start:]:
            if len(row)<=qcol:
                continue
            q=clean(row[qcol])
            if not q:
                continue
            opts=[]
            for idx in (acol,bcol,ccol,dcol):
                opts.append(clean(row[idx]) if idx is not None and idx < len(row) else "")
            if len(opts) != 4 or any(not x for x in opts):
                continue
            answer=answer_text(row[anscol] if anscol is not None and anscol < len(row) else "", opts)
            marks=clean(row[markscol]) if markscol is not None and markscol < len(row) else "1"
            parsed.append({"question":q,"options":opts,"answer":answer,"marks":marks})

    # Then read paragraphs for the simple Question/A/B/C/D/Answer format.
    lines=[clean(p.text) for p in document.paragraphs if clean(p.text)]
    i=0
    while i < len(lines):
        line=lines[i]
        qm=re.match(r"^(?:question\s*)?(\d+)[\.\):\-]?\s*(.+)$", line, re.I)
        if not qm:
            i += 1
            continue

        q=clean(qm.group(2))
        opts=[]
        answer=""
        marks="1"
        j=i+1
        while j < len(lines) and len(opts)<4:
            om=re.match(r"^([A-D])[\.\):\-]\s*(.+)$", lines[j], re.I)
            if om:
                opts.append(clean(om.group(2)))
                j += 1
            else:
                break
        if len(opts)==4:
            if j < len(lines):
                am=re.match(r"^(?:correct\s*)?answer\s*[:\-]\s*(.+)$", lines[j], re.I)
                if am:
                    answer=answer_text(am.group(1),opts)
                    j += 1
            if j < len(lines):
                mm=re.match(r"^marks?\s*[:\-]\s*(.+)$", lines[j], re.I)
                if mm:
                    marks=clean(mm.group(1))
                    j += 1
            if answer:
                parsed.append({"question":q,"options":opts,"answer":answer,"marks":marks})
                i=j
                continue
        i += 1

    if not parsed:
        return [], (
            "No questions were found. Use the sample Word format: "
            "Question, Option A, Option B, Option C, Option D, Answer, Marks."
        )

    # Validate and remove exact duplicate question entries from the same upload.
    final=[]
    seen=set()
    for item in parsed:
        key=item["question"].casefold()
        if key in seen:
            continue
        seen.add(key)
        if len(set(item["options"])) != 4:
            continue
        if item["answer"] not in item["options"]:
            return [], f'Answer does not match any option for question: "{item["question"]}"'
        try:
            marks=max(0.25,float(item["marks"] or 1))
        except ValueError:
            marks=1
        item["marks"]=marks
        item["type"]="mcq"
        final.append(item)

    return final, None

def read_question_form():
    kind=request.form.get("type","mcq")
    question=request.form.get("question","").strip()
    if not question: return None,"Question is required."
    marks=max(.25,float(request.form.get("marks","1") or 1))
    item={"type":kind,"question":question,"marks":marks}
    if kind=="mcq":
        options=[request.form.get(f"option{i}","").strip() for i in range(1,5)]
        ix=request.form.get("answer_index","")
        if any(not x for x in options) or len(set(options))<4 or ix not in ("0","1","2","3"): return None,"Enter four different options and select the correct answer."
        item.update({"options":options,"answer":options[int(ix)]})
    else: item.update({"options":[],"answer":""})
    return item,None

@app.route("/teacher/delete-course",methods=["POST"])
@role_required("teacher")
def teacher_delete_course():
    dept=request.form.get("department","").strip()
    course=request.form.get("course","").strip()
    data=load_courses()
    if dept in data:
        data[dept]=[c for c in data[dept] if c.get("name")!=course]
        if not data[dept]:
            del data[dept]
        save_json(COURSES_FILE,data)
        save_json(QUESTIONS_FILE,[q for q in load_questions() if not(q.get("department")==dept and q.get("course")==course)])
        save_json(RESULTS_FILE,[r for r in load_results() if not(r.get("department")==dept and r.get("course")==course)])
        if session.get("department")==dept and session.get("course")==course:
            session.pop("department",None)
            session.pop("course",None)
    return redirect(url_for("teacher_courses"))


@app.route("/teacher/import-word", methods=["GET", "POST"])
@role_required("teacher")
def teacher_import_word():
    if request.method == "POST":
        uploaded=request.files.get("word_file")
        if not uploaded or not uploaded.filename:
            return render_template("teacher_import.html", error="Please choose a Word .docx file.", imported=0)
        questions,error=parse_word_questions(uploaded)
        if error:
            return render_template("teacher_import.html", error=error, imported=0)

        dept=session.get("department")
        course=session.get("course")
        info=course_info(dept,course) or {}
        course_code=info.get("code","")
        data=load_questions()
        next_id=max([int(x.get("id",0)) for x in data] or [0])+1

        existing_questions={
            (q.get("department"),q.get("course"),clean_question_key(q.get("question","")))
            for q in data
        }
        added=0
        skipped=0
        for q in questions:
            key=(dept,course,clean_question_key(q["question"]))
            if key in existing_questions:
                skipped += 1
                continue
            q.update({
                "id":next_id,
                "department":dept,
                "course":course,
                "course_code":course_code
            })
            data.append(q)
            existing_questions.add(key)
            next_id += 1
            added += 1

        save_json(QUESTIONS_FILE,data)
        return render_template("teacher_import.html", error=None, imported=added, skipped=skipped)

    return render_template("teacher_import.html", error=None, imported=0, skipped=0)

def clean_question_key(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()

@app.route("/teacher/add",methods=["GET","POST"])
@role_required("teacher")
def teacher_add():
    if request.method=="POST":
        q,e=read_question_form()
        if e: return render_template("teacher_form.html",title="Add Question",action=url_for("teacher_add"),question=request.form.get("question",""),options=[request.form.get(f"option{i}","") for i in range(1,5)],answer_index=request.form.get("answer_index",""),error=e)
        data=load_questions(); q.update({"id":max([x.get("id",0) for x in data] or [0])+1,"department":session["department"],"course":session["course"],"course_code":(course_info(session["department"],session["course"]) or {}).get("code","")})
        data.append(q); save_json(QUESTIONS_FILE,data); return redirect(url_for("teacher_dashboard"))
    return render_template("teacher_form.html",title="Add Question",action=url_for("teacher_add"),question="",options=[""]*4,answer_index="",error=None)

@app.route("/teacher/edit/<int:question_id>",methods=["GET","POST"])
@role_required("teacher")
def teacher_edit(question_id):
    data=load_questions(); q=next((x for x in data if x.get("id")==question_id and x.get("department")==session.get("department") and x.get("course")==session.get("course")),None)
    if not q: return redirect(url_for("teacher_dashboard"))
    if request.method=="POST":
        new,e=read_question_form()
        if not e: q.update(new); save_json(QUESTIONS_FILE,data); return redirect(url_for("teacher_dashboard"))
        return render_template("teacher_form.html",title="Edit Question",action=url_for("teacher_edit",question_id=question_id),question=request.form.get("question",""),options=[request.form.get(f"option{i}","") for i in range(1,5)],answer_index=request.form.get("answer_index",""),error=e)
    return render_template("teacher_form.html",title="Edit Question",action=url_for("teacher_edit",question_id=question_id),question=q["question"],options=q.get("options",[""]*4),answer_index=q.get("options",[]).index(q["answer"]) if q.get("answer") in q.get("options",[]) else "",error=None)

@app.route("/teacher/delete/<int:question_id>",methods=["POST"])
@role_required("teacher")
def teacher_delete(question_id):
    save_json(QUESTIONS_FILE,[q for q in load_questions() if not(q.get("id")==question_id and q.get("department")==session.get("department") and q.get("course")==session.get("course"))])
    return redirect(url_for("teacher_dashboard"))

@app.route("/teacher/delete-all",methods=["POST"])
@role_required("teacher")
def teacher_delete_all():
    save_json(QUESTIONS_FILE,[q for q in load_questions() if not(q.get("department")==session.get("department") and q.get("course")==session.get("course"))])
    return redirect(url_for("teacher_dashboard"))


@app.route("/teacher/review/<result_id>", methods=["GET", "POST"])
@role_required("teacher")
def teacher_review(result_id):
    results = load_results()
    target = next((r for r in results if r.get("result_id") == result_id
                   and r.get("department") == session.get("department")
                   and r.get("course") == session.get("course")), None)
    if not target:
        return redirect(url_for("teacher_dashboard"))
    if request.method == "POST":
        written = target.get("written", [])
        awarded = 0.0
        for i, answer in enumerate(written):
            try:
                mark = float(request.form.get(f"mark{i}", "0"))
            except ValueError:
                mark = 0.0
            mark = max(0.0, min(mark, float(answer.get("marks", 1))))
            answer["awarded"] = mark
            awarded += mark
        target["written_score"] = round(awarded, 2)
        target["score"] = round(float(target.get("score", 0)) + awarded, 2)
        target["percentage"] = round(target["score"] / float(target.get("total", 1)) * 100, 2) if target.get("total") else 0
        target["written_reviewed"] = True
        save_json(RESULTS_FILE, results)
        return redirect(url_for("teacher_dashboard"))
    return render_template("written_review.html", result=target)

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("home"))

if __name__=="__main__":
    app.run(debug=True)
