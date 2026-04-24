from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from db import get_connection
import hashlib
from flask import send_file
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

student_bp = Blueprint('student', __name__)

def get_semester_from_session(base_ay: str, selected_ay: str, selected_session: str) -> int:
    base_start = int(base_ay.split('-')[0])
    selected_start = int(selected_ay.split('-')[0])

    year_diff = selected_start - base_start

    if selected_session.upper() == 'ODD':
        return year_diff * 2 + 1
    else:
        return year_diff * 2 + 2

@student_bp.route('/student')
def student_login_page():
    connection = get_connection()
    cursor = connection.cursor()

    try:
        year_cursor = connection.cursor()
        cursor.callproc("get_student_login_academic_years_proc", [year_cursor])
        academic_years = year_cursor.fetchall()
        year_cursor.close()

        session_cursor = connection.cursor()
        cursor.callproc("get_student_login_sessions_proc", [session_cursor])
        sessions = session_cursor.fetchall()
        session_cursor.close()

        print("Academic Years:", academic_years)
        print("Sessions:", sessions)

        return render_template(
            "student_login.html",
            academic_years=academic_years,
            sessions=sessions
        )

    except Exception as e:
        print("Student login page error:", e)
        flash(f"Dropdown loading error: {str(e)}", "error")
        return render_template(
            "student_login.html",
            academic_years=[],
            sessions=[]
        )

    finally:
        cursor.close()
        connection.close()


@student_bp.route('/student/login', methods=['POST'])
def student_login():
    login_id = request.form.get("login_id")
    password = request.form.get("password")
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    academic_year = request.form.get("academic_year")
    session_type = request.form.get("session_type")

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc(
            "student_login_proc",
            [login_id, password_hash, academic_year, session_type, out_cursor]
        )
        student = out_cursor.fetchone()
        out_cursor.close()

        print("Login result:", student)

        if not student:
            flash("Invalid credentials or student is not approved for selected academic year/session.", "error")
            return redirect(url_for('student.student_login_page'))

        session['student_logged_in'] = True
        session['student_reg_id'] = student[1]   # REG_ID
        session['student_id'] = student[2]       # STUDENT_ID
        session['student_name'] = f"{student[11] or ''} {student[12] or ''} {student[13] or ''}".strip()
        session['student_academic_year'] = student[39] 
        session['student_academic_year'] = academic_year   # ACADEMIC_YEAR
        session['student_session_type'] = session_type
        session['student_base_academic_year'] = student[39] # SESSION_TYPE

        return redirect(url_for('student.student_dashboard'))

    except Exception as e:
        print("Student login error:", e)
        flash(f"Login error: {str(e)}", "error")
        return redirect(url_for('student.student_login_page'))

    finally:
        cursor.close()
        connection.close()



@student_bp.route('/student/dashboard')
def student_dashboard():
    if not session.get('student_logged_in'):
        return redirect(url_for('student.student_login_page'))

    reg_id = session.get('student_reg_id')

    if not reg_id:
        flash("Student registration id not found in session. Please login again.", "error")
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # old dashboard student details
        out_cursor = connection.cursor()
        cursor.callproc("get_student_dashboard_details_proc", [int(reg_id), out_cursor])
        student = out_cursor.fetchone()
        out_cursor.close()

        if not student:
            flash("Student record not found.", "error")
            return redirect(url_for('student.student_login_page'))

        # current academic state
        state_cursor = connection.cursor()
        cursor.callproc("get_student_current_state_proc", [int(reg_id), state_cursor])
        student_state = state_cursor.fetchone()
        state_cursor.close()

        # current semester courses only
        course_cursor = connection.cursor()
        cursor.callproc("get_current_opted_courses_proc", [int(reg_id), course_cursor])
        current_courses = course_cursor.fetchall()
        course_cursor.close()

        modules = [
            {"title": "Registration Management", "subtitle1": "Student registration", "subtitle2": "course-registartion ", "icon": "🧾","url": "student.studentregister"},
           
            {"title": "Faculty Advisor", "subtitle1": "Faculty Advisor", "subtitle2": "Management", "icon": "👨‍🏫","url": "student.faculty_advisor"},
            {"title": "Result", "subtitle1": "Student Grade card", "subtitle2": "Attendance", "icon": "📊","url": "student.result"},
           
            {"title": "Feedback", "subtitle1": "Student Feedback", "subtitle2": "Forms", "icon": "💬","url": "student.feedback"}
        ]

        return render_template(
            "student_dashboard.html",
            student=student,
            student_state=student_state,
            current_courses=current_courses,
            modules=modules
        )

    except Exception as e:
        print("Dashboard error:", e)
        flash(f"Dashboard error: {str(e)}", "error")
        return redirect(url_for('student.student_login_page'))

    finally:
        cursor.close()
        connection.close()



@student_bp.route('/student/logout')
def student_logout():
    session.clear()
    return redirect(url_for('student.student_login_page'))

@student_bp.route('/exams')
def exams():
    return render_template('exams.html')

@student_bp.route('/feedback')
def feedback():
    return render_template('feedback.html')

@student_bp.route('/studentregister')
def studentregister():
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # 1. student details
        ref_cursor1 = connection.cursor()
        cursor.callproc('get_approved_student_details_proc', [
            session['student_reg_id'],
            ref_cursor1
        ])
        student = ref_cursor1.fetchone()
        ref_cursor1.close()
        
        current_academic_year = student[39]
        current_session_type = student[41]

        selected_academic_year = session.get('student_academic_year')
        selected_session_type = session.get('student_session_type')

        is_current_session = (
            current_academic_year == selected_academic_year and
            current_session_type == selected_session_type
)
       
        
       # 2. available courses
        available_courses = []

        if is_current_session:
    # 2A. regular courses
           ref_cursor2 = connection.cursor()
           cursor.callproc('get_student_regular_courses_proc', [
             session['student_reg_id'],
             ref_cursor2
      ])
           regular_courses = ref_cursor2.fetchall()
           ref_cursor2.close()

    # 2B. backlog courses
           ref_cursor3 = connection.cursor()
           cursor.callproc('get_student_backlog_courses_proc', [
               session['student_reg_id'],
               ref_cursor3
      ])
           backlog_courses = ref_cursor3.fetchall()
           ref_cursor3.close()

    # combine without duplicates
           course_map = {}
           for c in regular_courses + backlog_courses:
             course_map[c[0]] = c

           available_courses = list(course_map.values())

        # 3. already registered or not
        count_var = cursor.var(int)
        cursor.callproc('check_student_course_registration_proc', [
            session['student_reg_id'],
            count_var
        ])
        already_registered = count_var.getvalue() > 0
        # 🔥 NEW CODE
        approved = False

        if already_registered:
           ref_cursor3 = connection.cursor()
           cursor.callproc('get_student_registered_courses_proc', [
              session['student_reg_id'],
              session.get('student_academic_year'),
              session.get('student_session_type'),
              ref_cursor3
           ])
           registered_courses = ref_cursor3.fetchall()
           ref_cursor3.close()

           if registered_courses:
             approved = False
             if registered_courses and len(registered_courses[0]) > 19:
                approved = all(
                   str(course[19]).strip().upper() == 'APPROVED'
                   for course in registered_courses
               )
             

        return render_template(
            'studentregister.html',
            student=student,
            available_courses=available_courses,
            already_registered=already_registered,
            approved=approved ,
            is_current_session=is_current_session
        )

    except Exception as e:
       print("Student register page error:", e)
       return f"Student register page error: {str(e)}"
    finally:
        cursor.close()
        connection.close()

@student_bp.route('/update_student_details', methods=['POST'])
def update_student_details():
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    cursor.callproc('update_approved_student_details_proc', [
        request.form['reg_id'],
        request.form.get('title'),
        request.form.get('first_name'),
        request.form.get('middle_name'),
        request.form.get('last_name'),
        request.form.get('student_name_exam'),
        request.form.get('father_name'),
        request.form.get('mother_name'),
        request.form.get('gender'),
        request.form.get('blood_group'),
        request.form.get('dob'),
        request.form.get('mobile_number'),
        request.form.get('email_id'),
        request.form.get('aadhaar_no'),
        request.form.get('apaar_id'),
        request.form.get('nationality'),
        request.form.get('perm_address'),
        request.form.get('perm_country'),
        request.form.get('perm_state'),
        request.form.get('perm_city'),
        request.form.get('perm_pin'),
        request.form.get('corr_address'),
        request.form.get('corr_country'),
        request.form.get('corr_state'),
        request.form.get('corr_city'),
        request.form.get('corr_pin')
    ])

    connection.commit()
    cursor.close()
    connection.close()

    flash('Student details updated successfully.', 'success')
    return redirect(url_for('student.studentregister'))


@student_bp.route('/submit_course_registration', methods=['POST'])
def submit_course_registration():
    
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    count_var = cursor.var(int)
    cursor.callproc('check_student_course_registration_proc', [
        session['student_reg_id'],
        count_var
    ])

    if count_var.getvalue() > 0:
        cursor.close()
        connection.close()
        flash("You have already registered courses.", "error")
        return redirect(url_for('student.studentregister'))

    selected_courses = request.form.getlist("selected_courses")
    selected_courses = [int(x) for x in selected_courses]

    ref_cursor = connection.cursor()
    cursor.callproc('get_student_available_courses_proc', [
       session['student_reg_id'],
       ref_cursor
])
    courses = ref_cursor.fetchall()
    ref_cursor.close()

    regular_course_ids = []
    backlog_course_ids = []

    for c in courses:
       course_id = c[0]
       course_source = str(c[12]).strip().upper()   # COURSE_SOURCE

       if course_source == 'REGULAR':
         regular_course_ids.append(course_id)
       elif course_source == 'BACKLOG':
        backlog_course_ids.append(course_id)

    selected_regular = [cid for cid in selected_courses if cid in regular_course_ids]
    selected_backlog = [cid for cid in selected_courses if cid in backlog_course_ids]

# 1. All backlog courses compulsory
    for backlog_id in backlog_course_ids:
           if backlog_id not in selected_courses:
                  cursor.close()
                  connection.close()
                  flash("All backlog courses are compulsory.", "error")
                  return redirect(url_for('student.studentregister'))

# 2. Exactly 5 regular courses compulsory
    if len(selected_regular) != 5:
            cursor.close()
            connection.close()
            flash("You must select exactly 5 regular semester courses.", "error")
            return redirect(url_for('student.studentregister'))
   # 2A. regular courses
    ref_cursor2 = connection.cursor()
    cursor.callproc('get_student_regular_courses_proc', [
      session['student_reg_id'],
      ref_cursor2
])
    regular_courses = ref_cursor2.fetchall()
    ref_cursor2.close()

# 2B. backlog courses
    ref_cursor3 = connection.cursor()
    cursor.callproc('get_student_backlog_courses_proc', [
       session['student_reg_id'],
       ref_cursor3
])
    backlog_courses = ref_cursor3.fetchall()
    ref_cursor3.close()

# combine and remove duplicates by course_id
    course_map = {}
    for c in regular_courses + backlog_courses:
       course_map[c[0]] = c

    available_courses = list(course_map.values())

    compulsory_courses = [
        c[0] for c in courses if c[12] != 'DE'
    ]

    for course_id in compulsory_courses:
        if course_id not in selected_courses:
            cursor.close()
            connection.close()
            flash("You must select all compulsory courses.", "error")
            return redirect(url_for('student.studentregister'))

    for course_id in selected_courses:
        cursor.callproc('register_single_opted_course_proc', [
            session['student_reg_id'],
            course_id
        ])

    connection.commit()

    cursor.close()
    connection.close()

    flash("Course registration successful!", "success")
    return redirect(url_for('student.studentregister'))


@student_bp.route('/download_registered_courses_pdf')
def download_registered_courses_pdf():
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # student details
        ref_cursor1 = connection.cursor()
        cursor.callproc('get_approved_student_details_proc', [
            session['student_reg_id'],
            ref_cursor1
        ])
        student = ref_cursor1.fetchone()
        ref_cursor1.close()

        # registered courses
        ref_cursor2 = connection.cursor()
        cursor.callproc('get_student_registered_courses_proc', [
            session['student_reg_id'],
            ref_cursor2
        ])
        courses = ref_cursor2.fetchall()
        ref_cursor2.close()

        if not student or not courses:
            flash("No registered courses found.", "error")
            return redirect(url_for('student.studentregister'))

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        elements = []

        # Title
        elements.append(Paragraph("Course Registration Details", styles['Title']))
        elements.append(Spacer(1, 12))

        # Student info
        student_name = f"{student[11] or ''} {student[12] or ''} {student[13] or ''}".strip()

        info_data = [
            ["Student Name", student_name],
            ["Enrollment No", student[3] or ""],
            ["Student ID", student[2] or ""],
            ["Program Type", student[4] or ""],
            ["Program Name", student[5] or ""],
            ["Program Title", student[6] or ""],
            ["Current Year", str(student[38] or "")],
            ["Current Semester", str(student[40] or "")],
            ["Academic Year", student[39] or ""],
            ["Session Type", student[41] or ""]
        ]

        info_table = Table(info_data, colWidths=[150, 320])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(info_table)
        elements.append(Spacer(1, 20))

        # Course table
        course_data = [["Sr No", "Course Code", "Course Title", "Course Type", "Credits"]]

        for i, course in enumerate(courses, start=1):
            course_data.append([
                str(i),
                str(course[13] or ""),  # COURSE_CODE
                str(course[14] or ""),  # COURSE_TITLE
                str(course[15] or ""),  # COURSE_TYPE
                str(course[16] or "")   # CREDITS
            ])

        course_table = Table(course_data, colWidths=[50, 100, 220, 80, 60])
        course_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.pink),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('PADDING', (0, 0), (-1, -1), 6),
        ]))
        elements.append(course_table)

        doc.build(elements)
        buffer.seek(0)

        return send_file(
            buffer,
            as_attachment=True,
            download_name="registered_courses.pdf",
            mimetype="application/pdf"
        )

    except Exception as e:
        print("PDF download error:", e)
        flash(f"PDF download error: {str(e)}", "error")
        return redirect(url_for('student.studentregister'))

    finally:
        cursor.close()
        connection.close()


@student_bp.route('/fee')
def fee():
    return render_template('fee.html')


@student_bp.route('/faculty')
def faculty():
    return render_template('faculty.html')


@student_bp.route('/result')
def result():
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        print("student_reg_id =", session.get('student_reg_id'))
        print("student_academic_year =", session.get('student_academic_year'))
        print("student_session_type =", session.get('student_session_type'))
        print("student_base_academic_year =", session.get('student_base_academic_year'))
        # student details
        ref_cursor = connection.cursor()
        cursor.callproc('get_approved_student_details_proc', [
            session['student_reg_id'],
            ref_cursor
        ])
        student = ref_cursor.fetchone()
        ref_cursor.close()

        if not student:
            flash("Student record not found.", "error")
            return redirect(url_for('student.student_dashboard'))

        # attendance summary
        out_present = cursor.var(int)
        out_absent = cursor.var(int)
        out_total = cursor.var(int)
        out_percentage = cursor.var(float)
        
        base_ay = session.get('student_base_academic_year')
        selected_ay = session.get('student_academic_year')
        selected_session = session.get('student_session_type')

        selected_semester = get_semester_from_session(
              base_ay,
              selected_ay,
              selected_session
)         
        print("selected_semester =", selected_semester)
        
        cursor.callproc(
            'get_student_attendance_summary_proc',
            [
                session['student_reg_id'],
                selected_semester,
                out_present,
                out_absent,
                out_total,
                out_percentage
            ]
        )

        total_present = out_present.getvalue() or 0
        total_absent = out_absent.getvalue() or 0
        total_days = out_total.getvalue() or 0
        attendance_percentage = out_percentage.getvalue() or 0
        # 🔥 grade card data
        ref_cursor2 = connection.cursor()
        cursor.callproc('get_student_gradecard_proc', [
        session['student_reg_id'],
        selected_semester,
        ref_cursor2
        ])
        grade_rows = ref_cursor2.fetchall()
        ref_cursor2.close()

# 🔥 CGPA
        out_cgpa = cursor.var(float)
        cursor.callproc('get_student_cgpa_proc', [
        session['student_reg_id'],
        
        out_cgpa
         ])
        cgpa = out_cgpa.getvalue() or 0
        return render_template(
            'result.html',
            student=student,
            total_present=total_present,
            total_absent=total_absent,
            total_days=total_days,
            attendance_percentage=attendance_percentage,
            grade_rows=grade_rows,
            cgpa=cgpa
        )

    except Exception as e:
        print("Student result page error:", e)
        flash(f"Result page error: {str(e)}", "error")
        return redirect(url_for('student.student_dashboard'))

    finally:
        cursor.close()
        connection.close()

@student_bp.route('/download_scorecard_pdf')
def download_scorecard_pdf():
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        ref_cursor1 = connection.cursor()
        cursor.callproc('get_approved_student_details_proc', [
            session['student_reg_id'],
            ref_cursor1
        ])
        student = ref_cursor1.fetchone()
        ref_cursor1.close()

        ref_cursor2 = connection.cursor()
        cursor.callproc('get_student_gradecard_proc', [
            session['student_reg_id'],
            ref_cursor2
        ])
        grade_rows = ref_cursor2.fetchall()
        ref_cursor2.close()

        if not student or not grade_rows:
            flash("No score card available.", "error")
            return redirect(url_for('student.result'))

        out_cgpa = cursor.var(float)
        cursor.callproc('get_student_cgpa_proc', [
            session['student_reg_id'],
            out_cgpa
        ])
        cgpa = out_cgpa.getvalue() or 0

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph("Student Score Card", styles['Title']))
        elements.append(Spacer(1, 12))

        student_name = f"{student[11] or ''} {student[12] or ''} {student[13] or ''}".strip()

        info_data = [
            ["Student Name", student_name],
            ["Enrollment No", student[3] or ""],
            ["Student ID", student[2] or ""],
            ["Program", student[6] or ""],
            ["Current Semester", str(student[40] or "")],
            ["CGPA", str(cgpa)]
        ]

        info_table = Table(info_data, colWidths=[150, 320])
        elements.append(info_table)
        elements.append(Spacer(1, 20))

        grade_data = [["Semester", "Course Code", "Course Title", "Grade"]]

        for row in grade_rows:
            grade_data.append([
                str(row[10] or ""),
                str(row[12] or ""),
                str(row[13] or ""),
                str(row[14] or "")
            ])

        grade_table = Table(grade_data)
        elements.append(grade_table)

        doc.build(elements)
        buffer.seek(0)

        return send_file(
            buffer,
            as_attachment=True,
            download_name="scorecard.pdf",
            mimetype="application/pdf"
        )

    finally:
        cursor.close()
        connection.close()


@student_bp.route('/faculty_advisor')
def faculty_advisor():
    if 'student_reg_id' not in session:
        return redirect(url_for('student.student_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        # student details
        ref_cursor1 = connection.cursor()
        cursor.callproc('get_approved_student_details_proc', [
            session['student_reg_id'],
            ref_cursor1
        ])
        student = ref_cursor1.fetchone()
        ref_cursor1.close()

        if not student:
            flash("Student record not found.", "error")
            return redirect(url_for('student.student_dashboard'))

        # selected semester derive
        base_ay = session.get('student_base_academic_year')
        selected_ay = session.get('student_academic_year')
        selected_session = session.get('student_session_type')

        selected_semester = get_semester_from_session(
            base_ay,
            selected_ay,
            selected_session
        )

        # faculty advisor
        ref_cursor2 = connection.cursor()
        cursor.callproc('get_student_faculty_advisor_proc', [
            session['student_reg_id'],
            ref_cursor2
        ])
        faculty_advisors = ref_cursor2.fetchall()
        ref_cursor2.close()

        # semester faculty
        ref_cursor3 = connection.cursor()
        cursor.callproc('get_student_semester_faculty_proc', [
            session['student_reg_id'],
            selected_semester,
            ref_cursor3
        ])
        semester_faculty = ref_cursor3.fetchall()
        ref_cursor3.close()

        return render_template(
            'faculty_advisor.html',
            student=student,
            selected_semester=selected_semester,
            faculty_advisors=faculty_advisors,
            semester_faculty=semester_faculty
        )

    except Exception as e:
        print("Faculty advisor page error:", e)
        flash(f"Faculty advisor page error: {str(e)}", "error")
        return redirect(url_for('student.student_dashboard'))

    finally:
        cursor.close()
        connection.close()