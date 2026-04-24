from flask import Blueprint, render_template, request, redirect, url_for, session,flash, jsonify
from db import get_connection
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import oracledb
import requests

def send_result_sms(mobile_number, student_name):
    try:
        url = "https://www.fast2sms.com/dev/bulkV2"

        message = f"Dear {student_name}, your result is available. Download your score card from student portal."

        payload = {
            "sender_id": "FSTSMS",
            "message": message,
            "language": "english",
            "route": "q",
            "numbers": str(mobile_number).strip()
        }

        headers = {
            "authorization": "CGu94cdAF6jIiy0LxDObt3szgp2V8Se5fm71ZaXkwUrHoQTKEvAsoaEmWT9fb7IH8ghMKLti1dN3yPlw",  # 🔥 replace this
            "Content-Type": "application/json"
        }

        response = requests.post(url, json=payload, headers=headers)

        print("SMS Response:", response.text)

    except Exception as e:
        print("SMS error:", e)

admin_bp = Blueprint('admin', __name__)

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_PASSWORD = "root123"

def send_approval_email(student_email, full_name, enrollment_no, student_id):
    sender_email = "vnitnagpur114@gmail.com"
    sender_password = "agbn hsov twus cstc"

    subject = "VNIT Nagpur Clg - Regarding Admissions"

    body = f"""Dear {full_name},

Congratulations!

Your admission is confirmed.

Enrollment No: {enrollment_no}
Student ID: {student_id}

Now you can proceed with the login.

Regards,
VNIT Nagpur Clg
Admissions Department
"""

    msg = MIMEMultipart()
    msg["From"] = sender_email
    msg["To"] = student_email
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, student_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print("Email error:", e)
        return False


@admin_bp.route('/admin')
def admin_login_page():
    return render_template("admin_login.html")


@admin_bp.route('/admin_login', methods=['POST'])
def admin_login():
    email = request.form['email']
    password = request.form['password']

    if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
        session['admin_logged_in'] = True
        session['admin_email'] = email
        return redirect(url_for('admin.admin_panel'))
    else:
        return """
        <script>
            alert("Invalid admin email or password");
            window.location.href="/admin";
        </script>
        """


@admin_bp.route('/admin_panel')
def admin_panel():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_total = cursor.var(int)
        cursor.callproc("get_total_students_proc", [out_total])
        total_students = out_total.getvalue()

        recent_cursor = connection.cursor()
        cursor.callproc("get_recent_students_proc", [recent_cursor])
        recent_students = recent_cursor.fetchall()
        recent_cursor.close()

        pending_cursor = connection.cursor()
        cursor.callproc("get_pending_students_proc", [pending_cursor])
        new_students = pending_cursor.fetchall()
        pending_cursor.close()

        return render_template(
            "admin_panel.html",
            total_students=total_students,
            recent_students=recent_students,
            new_students=new_students
        )

    finally:
        cursor.close()
        connection.close()

@admin_bp.route('/approve_student/<int:reg_id>', methods=['POST'])
def approve_student(reg_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc("approve_student_proc", [reg_id])
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.admin_panel'))

@admin_bp.route('/admissions/resend_email/<int:student_id>', methods=['POST'])
def resend_admission_email(student_id):

    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_student_full_details_proc", [student_id, out_cursor])
        student = out_cursor.fetchone()
        out_cursor.close()

        if not student:
            flash("Student not found.", "error")
            return redirect(url_for('admin.admissions'))

        full_name = f"{student[10] or ''} {student[11] or ''} {student[12] or ''}".strip()
        email_id = student[20]
        enrollment_no = student[2]
        student_id_value = student[1]

        email_sent = send_approval_email(
            email_id,
            full_name,
            enrollment_no,
            student_id_value
        )

        if email_sent:
            flash("Email sent successfully.", "success")
        else:
            flash("Email could not be sent.", "warning")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.admission_student_detail', student_id=student_id))



@admin_bp.route('/reject_student/<int:reg_id>', methods=['POST'])
def reject_student(reg_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc("reject_student_proc", [reg_id])
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.admin_panel'))


@admin_bp.route('/students')
def students():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_all_students_proc", [out_cursor])
        students = out_cursor.fetchall()
        out_cursor.close()

        return render_template("students.html", students=students)

    finally:
        cursor.close()
        connection.close()

# =========================================================
# APPROVED STUDENTS SECTION
# =========================================================

@admin_bp.route('/students_section', methods=['GET'])
def students_section():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    selected_program = request.args.get('program_type', '')
    selected_department = request.args.get('department', '')
    selected_year = request.args.get('current_year')

    if selected_year and selected_year.isdigit():
         selected_year_int = int(selected_year)
    else:
         selected_year_int = None

    connection = get_connection()
    cursor = connection.cursor()

    departments = []
    students = []

    try:
        # Load departments
        if selected_program:
            dept_cursor = connection.cursor()
            cursor.callproc(
                "get_student_tab_departments_proc",
                [selected_program, dept_cursor]
            )
            departments = dept_cursor.fetchall()
            print("Departments:", departments)
            dept_cursor.close()

        # Load students
        if selected_program and selected_department and selected_year_int is not None:
            print("Selected program:", selected_program)
            print("Selected department:", selected_department)
            print("Selected year:", selected_year)

            student_cursor = connection.cursor()

            cursor.callproc(
                    "get_approved_students_by_filter_proc",
                    [selected_program, selected_department, selected_year_int, student_cursor]
                )

            students = student_cursor.fetchall()
            print("Students:", students)

            student_cursor.close()

        return render_template(
            'students_section.html',
            selected_program=selected_program,
            selected_department=selected_department,
            selected_year=selected_year,
            departments=departments,
            students=students
        )

    finally:
        cursor.close()
        connection.close()





@admin_bp.route('/verify_admin_password', methods=['POST'])
def verify_admin_password():
    # Security check: only logged-in admins can hit this endpoint
    if not session.get('admin_logged_in'):
        return jsonify({"success": False, "message": "Unauthorized"}), 403
        
    data = request.json
    admin_input = data.get('admin_pass')

    # Per your requirement: the secret key is root123
    if admin_input == "root123":
        return jsonify({"success": True})
    else:
        return jsonify({"success": False, "message": "Incorrect Admin Password! Access Denied."})



        
@admin_bp.route('/students_section/reveal_password/<int:reg_id>', methods=['POST'])
def reveal_student_password(reg_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    admin_password = request.form.get("admin_password")
    selected_semester = request.form.get("selected_semester", type=int)

    connection = get_connection()
    cursor = connection.cursor()

    try:
        detail_cursor = connection.cursor()
        cursor.callproc("get_approved_student_full_details_proc", [reg_id, detail_cursor])
        student = detail_cursor.fetchone()
        detail_cursor.close()

        semester_courses = []
        if selected_semester:
            sem_cursor = connection.cursor()
            cursor.callproc("get_student_courses_by_semester_proc", [reg_id, selected_semester, sem_cursor])
            semester_courses = sem_cursor.fetchall()
            sem_cursor.close()

        all_cursor = connection.cursor()
        cursor.callproc("get_student_all_courses_proc", [reg_id, all_cursor])
        all_courses = all_cursor.fetchall()
        all_cursor.close()

        out_password = cursor.var(str)

        try:
            cursor.callproc("reveal_student_password_proc", [reg_id, admin_password, out_password])
            revealed_password = out_password.getvalue()
        except Exception:
            flash("Invalid admin password", "error")
            revealed_password = None

        return render_template(
            "student_courses_detail.html",
            reg_id=reg_id,
            student=student,
            selected_semester=selected_semester,
            semester_courses=semester_courses,
            all_courses=all_courses,
            revealed_password=revealed_password
        )

    finally:
        cursor.close()
        connection.close()        
        





# =========================================================
# ADMISSIONS SECTION
# =========================================================

@admin_bp.route('/admissions')
def admissions():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_pending_admissions_proc", [out_cursor])
        students = out_cursor.fetchall()
        out_cursor.close()

        return render_template("admin_admissions.html", students=students)

    finally:
        cursor.close()
        connection.close()


@admin_bp.route('/admissions/student/<int:student_id>')
def admission_student_detail(student_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_student_full_details_by_regid_proc", [student_id, out_cursor])
        student = out_cursor.fetchone()
        out_cursor.close()

        if not student:
            flash("Student not found.", "error")
            return redirect(url_for('admin.admissions'))

        return render_template("admin_student_detail.html", student=student)

    finally:
        cursor.close()
        connection.close()




@admin_bp.route('/admissions/approve/<int:reg_id>', methods=['POST'])
def approve_admission(reg_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_student_full_details_by_regid_proc", [reg_id, out_cursor])
        student = out_cursor.fetchone()
        out_cursor.close()

        if not student:
            flash("Student not found.", "error")
            return redirect(url_for('admin.admissions'))

        full_name = f"{student[10] or ''} {student[11] or ''} {student[12] or ''}".strip()
        email_id = student[20]
        enrollment_no = student[2]
        student_id_value = student[1]

        cursor.callproc("approve_student_proc", [reg_id])
        connection.commit()

        email_sent = send_approval_email(email_id, full_name, enrollment_no, student_id_value)

        if email_sent:
            flash("Student approved successfully and email sent.", "success")
        else:
            flash("Student approved successfully but email could not be sent.", "warning")

    except Exception as e:
        connection.rollback()
        flash(f"Error approving student: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.admissions'))





@admin_bp.route('/admissions/update/<int:student_id>', methods=['POST'])
def update_admission_student(student_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    dob = request.form.get("dob")
    dob_obj = None

    if dob:
        try:
            dob_obj = datetime.strptime(dob, "%Y-%m-%d")
        except:
            dob_obj = None

    try:
        cursor.callproc(
            "update_student_admission_proc",
            [
                student_id,
                request.form.get("program_type"),
                request.form.get("program_name"),
                request.form.get("program_title"),
                request.form.get("allotment_category"),
                request.form.get("candidate_category"),
                request.form.get("admission_quota"),
                request.form.get("title"),
                request.form.get("first_name"),
                request.form.get("middle_name"),
                request.form.get("last_name"),
                request.form.get("student_name_exam"),
                request.form.get("father_name"),
                request.form.get("mother_name"),
                request.form.get("gender"),
                request.form.get("blood_group"),
                dob_obj,
                request.form.get("mobile_number"),
                request.form.get("email_id"),
                request.form.get("aadhaar_no"),
                request.form.get("apaar_id"),
                request.form.get("nationality"),
                request.form.get("perm_address"),
                request.form.get("perm_country"),
                request.form.get("perm_state"),
                request.form.get("perm_city"),
                request.form.get("perm_pin"),
                request.form.get("corr_address"),
                request.form.get("corr_country"),
                request.form.get("corr_state"),
                request.form.get("corr_city"),
                request.form.get("corr_pin"),
                request.form.get("enrollment_no"),
                int(request.form.get("current_year")) if request.form.get("current_year") else None,
                request.form.get("status")
            ]
        )
        connection.commit()
        flash("Student details updated successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error updating student: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.admission_student_detail', student_id=student_id))


@admin_bp.route('/admissions/delete/<int:student_id>', methods=['POST'])
def delete_admission_student(student_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc("delete_student_admission_proc", [student_id])
        connection.commit()
        flash("Student deleted successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error deleting student: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.admissions'))


@admin_bp.route('/admin_logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin.admin_login_page'))


# =========================================================
# ACADEMICS SECTION
# =========================================================

@admin_bp.route('/academics')
def academics():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    selected_program = request.args.get('program', 'BTECH').upper()

    connection = get_connection()
    cursor = connection.cursor()

    try:
        dept_cursor = connection.cursor()
        cursor.callproc("get_departments_by_program_proc", [selected_program, dept_cursor])
        departments = dept_cursor.fetchall()
        dept_cursor.close()

        return render_template(
            "academics.html",
            selected_program=selected_program,
            departments=departments
        )

    finally:
        cursor.close()
        connection.close()


@admin_bp.route('/add_department', methods=['POST'])
def add_department():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    program_type = request.form['program_type'].upper()
    department_name = request.form['department_name']

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc("add_department_proc", [program_type, department_name])
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.academics', program=program_type))


@admin_bp.route('/department_explore/<int:department_id>')
def department_explore(department_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        dept_cursor = connection.cursor()
        cursor.callproc("get_department_detail_proc", [department_id, dept_cursor])
        department = dept_cursor.fetchone()
        dept_cursor.close()

        if not department:
            return "Department not found"

        program_type = department[1]

        if program_type == "MTECH":
            semesters = [
                {"year": 1, "semester": 1},
                {"year": 1, "semester": 2},
                {"year": 2, "semester": 3},
                {"year": 2, "semester": 4}
            ]
        else:
            semesters = [
                {"year": 1, "semester": 1},
                {"year": 1, "semester": 2},
                {"year": 2, "semester": 3},
                {"year": 2, "semester": 4},
                {"year": 3, "semester": 5},
                {"year": 3, "semester": 6},
                {"year": 4, "semester": 7},
                {"year": 4, "semester": 8}
            ]

        semester_courses = {}

        for sem in semesters:
            course_cursor = connection.cursor()
            cursor.callproc(
                "get_courses_by_semester_proc",
                [department_id, sem["semester"], course_cursor]
            )
            semester_courses[sem["semester"]] = course_cursor.fetchall()
            course_cursor.close()

        return render_template(
            "department_explore.html",
            department=department,
            semesters=semesters,
            semester_courses=semester_courses
        )

    finally:
        cursor.close()
        connection.close()


@admin_bp.route('/add_course', methods=['POST'])
def add_course():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    program_type = request.form['program_type'].upper()
    department_id = int(request.form['department_id'])
    year_no = int(request.form['year_no'])
    semester_no = int(request.form['semester_no'])

    sr_no = int(request.form['sr_no'])
    course_code = request.form['course_code']
    course_title = request.form['course_title']
    lecture_hours = int(request.form['lecture_hours'])
    tutorial_hours = int(request.form['tutorial_hours'])
    practical_hours = int(request.form['practical_hours'])
    credits = int(request.form['credits'])
    course_type = request.form['course_type']
    prerequisite = request.form['prerequisite']

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc(
            "add_course_proc",
            [
                program_type,
                department_id,
                year_no,
                semester_no,
                sr_no,
                course_code,
                course_title,
                lecture_hours,
                tutorial_hours,
                practical_hours,
                credits,
                course_type,
                prerequisite
            ]
        )
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.department_explore', department_id=department_id))


@admin_bp.route('/students_section/view/<int:reg_id>')
def view_approved_student(reg_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    selected_semester = request.args.get('semester', type=int)

    connection = get_connection()
    cursor = connection.cursor()

    try:
        detail_cursor = connection.cursor()
        cursor.callproc("get_approved_student_full_details_proc", [reg_id, detail_cursor])
        student = detail_cursor.fetchone()
        detail_cursor.close()

        if not student:
            flash("Student not found.", "error")
            return redirect(url_for('admin.students_section'))

        # current semester from approved_student table
        current_semester_no = student[40]

        # current semester courses
        current_course_cursor = connection.cursor()
        cursor.callproc("get_opted_courses_by_regid_semester_proc", [reg_id, current_semester_no, current_course_cursor])
        current_semester_courses = current_course_cursor.fetchall()
        current_semester_approved = False
        if current_semester_courses:
           current_semester_approved = all(
              str(course[18]).strip().upper()=='APPROVED'
              for course in current_semester_courses
           )
        current_course_cursor.close()

        # selected semester courses
        semester_courses = []
        if selected_semester:
         sem_cursor = connection.cursor()
         cursor.callproc("get_opted_courses_by_regid_semester_proc", [reg_id, selected_semester, sem_cursor])
         semester_courses = sem_cursor.fetchall()
         sem_cursor.close()
        
        selected_semester_approved = False
        if semester_courses:
            selected_semester_approved = all(
               str(course[18]).strip().upper() == 'APPROVED'
               for course in semester_courses
            )
        
        return render_template(
            "student_courses_detail.html",
            student=student,
            current_semester_courses=current_semester_courses,
            semester_courses=semester_courses,
            selected_semester=selected_semester,
            reg_id=reg_id,
            revealed_password=None,
            current_semester_approved=current_semester_approved,
            selected_semester_approved=selected_semester_approved
        )

    finally:
        cursor.close()
        connection.close()
        
@admin_bp.route('/students_section/approve_semester/<int:reg_id>', methods=['POST'])
def approve_semester_courses(reg_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    semester_no = int(request.form.get('semester_no'))

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_approved_student_full_details_proc", [reg_id, out_cursor])
        student = out_cursor.fetchone()
        out_cursor.close()

        if not student:
            flash("Student not found.", "error")
            return redirect(url_for('admin.students_section'))

        cursor.callproc("approve_student_semester_courses_proc", [reg_id, semester_no])
        connection.commit()

        mobile_number = student[20]

        # SMS integration can be added here
        print(f"Send SMS to {mobile_number}: Your semester {semester_no} course registration is approved.")

        flash(f"Semester {semester_no} courses approved successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error approving semester courses: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.view_approved_student', reg_id=reg_id, semester=semester_no))    

@admin_bp.route('/attendance', methods=['GET'])
def attendance():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))
    
    selected_session_type = request.args.get('session_type', '')
    selected_academic_year = request.args.get('academic_year', '')
    selected_program = request.args.get('program_type', '')
    selected_department = request.args.get('program_name', '')
    selected_year = request.args.get('current_year', '')
    selected_semester = request.args.get('semester_no', '')
    attendance_date = request.args.get('attendance_date', '')

    connection = get_connection()
    cursor = connection.cursor()

    programs = []
    departments = []
    years = []
    semesters = []
    students = []
    existing_attendance = {}

    try:
        # programs
        prog_cursor = connection.cursor()
        cursor.callproc("get_all_programs_proc", [prog_cursor])
        programs = prog_cursor.fetchall()
        prog_cursor.close()

        # departments
        if selected_program:
            dept_cursor = connection.cursor()
            cursor.callproc(
                "get_departments_by_program_attendance_proc",
                [selected_program, dept_cursor]
            )
            departments = dept_cursor.fetchall()
            dept_cursor.close()

            year_cursor = connection.cursor()
            cursor.callproc(
                "get_years_by_program_proc",
                [selected_program, year_cursor]
            )
            years = year_cursor.fetchall()
            year_cursor.close()

        # semesters
        if selected_program and selected_year:
            sem_cursor = connection.cursor()
            cursor.callproc(
                "get_semesters_by_program_year_proc",
                [selected_program, int(selected_year), sem_cursor]
            )
            semesters = sem_cursor.fetchall()
            sem_cursor.close()

        # students
        if selected_program and selected_department and selected_year and selected_semester:
            student_cursor = connection.cursor()
            cursor.callproc(
                "get_students_for_attendance_proc",
                [
                    selected_program,
                    selected_department,
                    int(selected_year),
                    int(selected_semester),
                    student_cursor
                ]
            )
            students = student_cursor.fetchall()
            student_cursor.close()

        # existing attendance
        if selected_program and selected_department and selected_year and selected_semester and attendance_date:
            attendance_cursor = connection.cursor()
            cursor.callproc(
                "get_attendance_by_filters_proc",
                [
                    selected_program,
                    selected_department,
                    int(selected_year),
                    int(selected_semester),
                    attendance_date,
                    attendance_cursor
                ]
            )
            attendance_rows = attendance_cursor.fetchall()
            attendance_cursor.close()

            existing_attendance = {
                row[0]: row[4] for row in attendance_rows
            }

        return render_template(
            "admin_attendance.html",
            programs=programs,
            departments=departments,
            years=years,
            semesters=semesters,
            students=students,
            existing_attendance=existing_attendance,
            selected_program=selected_program,
            selected_department=selected_department,
            selected_year=selected_year,
            selected_semester=selected_semester,
            attendance_date=attendance_date,
            selected_session_type=selected_session_type,
            selected_academic_year=selected_academic_year,
        )

    finally:
        cursor.close()
        connection.close()  
        
@admin_bp.route('/save_attendance', methods=['POST'])
def save_attendance():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))
    
    session_type = request.form.get('session_type')
    academic_year = request.form.get('academic_year')
    program_type = request.form.get('program_type')
    program_name = request.form.get('program_name')
    current_year = request.form.get('current_year')
    semester_no = request.form.get('semester_no')
    attendance_date = request.form.get('attendance_date')

    reg_ids = request.form.getlist('reg_id')
    student_ids = request.form.getlist('student_id')
    enrollment_nos = request.form.getlist('enrollment_no')
    student_names = request.form.getlist('student_name')
    statuses = request.form.getlist('status')

    connection = get_connection()
    cursor = connection.cursor()

    try:
        for i in range(len(reg_ids)):
            status_val = int(statuses[i])

            if status_val not in [0, 1]:
                flash("Attendance must be only 0 or 1.", "error")
                return redirect(url_for(
                    'admin.attendance',
                    program_type=program_type,
                    program_name=program_name,
                    current_year=current_year,
                    semester_no=semester_no,
                    attendance_date=attendance_date,
                    session_type=session_type,
                    academic_year=academic_year
                ))

            cursor.callproc(
                "save_student_attendance_proc",
                [
                    int(reg_ids[i]),
                    student_ids[i],
                    enrollment_nos[i],
                    student_names[i],
                    program_type,
                    program_name,
                    int(current_year),
                    int(semester_no),
                    attendance_date,
                    status_val,
                    session.get('admin_email', 'admin'),
                    session_type,
                    academic_year
                ]
            )

        connection.commit()
        flash("Attendance saved successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error saving attendance: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for(
        'admin.attendance',
        program_type=program_type,
        program_name=program_name,
        current_year=current_year,
        semester_no=semester_no,
        attendance_date=attendance_date
    ))         
    
@admin_bp.route('/marks_results', methods=['GET'])
def marks_results():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    selected_program_id = request.args.get('program_id', '')
    selected_program_name = request.args.get('program_name', '')
    selected_department_id = request.args.get('department_id', '')
    selected_department_name = request.args.get('department_name', '')
    selected_year = request.args.get('year_no', '')
    selected_semester = request.args.get('semester_no', '')
    selected_course_id = request.args.get('course_id', '')
    selected_course_code = request.args.get('course_code', '')
    selected_course_title = request.args.get('course_title', '')

    connection = get_connection()
    cursor = connection.cursor()
   
    programs = []
    departments = []
    years = []
    semesters = []
    courses = []
    students = []
    existing_results = []

    try:
        # programs from existing proc
        prog_cursor = connection.cursor()
        cursor.callproc("get_programs_proc", [prog_cursor])
        programs = prog_cursor.fetchall()
        # 🔥 generate years from program table
        if selected_program_id:
           for prog in programs:
              if str(prog[0]) == str(selected_program_id):
                 total_years = int(prog[2])   # 👈 important
                 years = [(i,) for i in range(1, total_years + 1)]
                 break
        prog_cursor.close()

        # departments from existing proc
        if selected_program_name:
            dept_cursor = connection.cursor()
            cursor.callproc(
                "get_departments_by_program_proc",
                [selected_program_name, dept_cursor]
            )
            departments = dept_cursor.fetchall()
            dept_cursor.close()
            
        if selected_year:
            year_no = int(selected_year)
            sem1 = ((year_no - 1) * 2) + 1
            sem2 = sem1 + 1
            semesters = [(sem1), (sem2)]     

        # semesters from selected program total_sem
       # if selected_program_id:
        #    for prog in programs:
         #       if str(prog[0]) == str(selected_program_id):
          #          total_sem = prog[3]
           #         semesters = list(range(1, int(total_sem) + 1))
            #        break

        # courses from existing proc
        if selected_department_id and selected_semester:
            course_cursor = connection.cursor()
            cursor.callproc(
                "get_courses_by_semester_proc",
                [int(selected_department_id), int(selected_semester), course_cursor]
            )
            courses = course_cursor.fetchall()
            course_cursor.close()

        # students
        if selected_program_name and selected_department_name and selected_year and selected_semester and selected_course_id:
            student_cursor = connection.cursor()
            cursor.callproc(
                "get_students_for_results_proc",
                [
                    selected_program_name,
                    selected_department_name,
                    int(selected_year),
                    int(selected_semester),
                    int(selected_course_id),
                    student_cursor
                ]
            )
             
            
              
            students = student_cursor.fetchall()
            student_cursor.close()

            result_cursor = connection.cursor()
            cursor.callproc(
                "get_existing_results_proc",
                [int(selected_course_id), int(selected_semester), result_cursor]
            )
            existing_results_rows = result_cursor.fetchall()
            result_cursor.close()

            existing_results = {row[0]: row[1] for row in existing_results_rows}

        return render_template(
            "admin_marks_results.html",
            programs=programs,
            departments=departments,
            years = years,
            semesters=semesters,
            courses=courses,
            students=students,
            existing_results=existing_results,
            selected_program_id=selected_program_id,
            selected_program_name=selected_program_name,
            selected_department_id=selected_department_id,
            selected_department_name=selected_department_name,
            selected_year=selected_year,
            selected_semester=selected_semester,
            selected_course_id=selected_course_id,
            selected_course_code=selected_course_code,
            selected_course_title=selected_course_title
        )

    finally:
        cursor.close()
        connection.close()    
        
@admin_bp.route('/save_student_results', methods=['POST'])
def save_student_results():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    program_id = request.form.get('program_id')
    program_name = request.form.get('program_name')
    department_id = request.form.get('department_id')
    department_name = request.form.get('department_name')
    year_no = request.form.get('year_no')
    semester_no = request.form.get('semester_no')
    course_id = request.form.get('course_id')
    course_code = request.form.get('course_code')
    course_title = request.form.get('course_title')

    reg_ids = request.form.getlist('reg_id')
    student_ids = request.form.getlist('student_id')
    enrollment_nos = request.form.getlist('enrollment_no')
    student_names = request.form.getlist('student_name')
    grades = request.form.getlist('grade')

    connection = get_connection()
    cursor = connection.cursor()

    try:
        allowed_grades = ['AA', 'AB', 'BB', 'BC', 'CC', 'CD', 'DD', 'FF', 'NP', 'NF', 'SS', 'ZZ', 'W']

        for i in range(len(reg_ids)):
            grade_val = (grades[i] or '').strip().upper()

            if grade_val not in allowed_grades:
                flash(f"Invalid grade for student {student_names[i]}.", "error")
                return redirect(url_for(
                    'admin.marks_results',
                    program_id=program_id,
                    program_name=program_name,
                    department_id=department_id,
                    department_name=department_name,
                    year_no=year_no,
                    semester_no=semester_no,
                    course_id=course_id,
                    course_code=course_code,
                    course_title=course_title
                ))

            cursor.callproc(
                "save_student_result_proc",
                [
                    int(reg_ids[i]),
                    student_ids[i],
                    enrollment_nos[i],
                    student_names[i],
                    int(program_id),
                    program_name,
                    int(department_id),
                    department_name,
                    int(year_no),
                    int(semester_no),
                    int(course_id),
                    course_code,
                    course_title,
                    grade_val,
                    session.get('admin_email', 'admin')
                ]
            )

        connection.commit()

        # SEND SMS TO ALL STUDENTS AFTER RESULT SAVE
        for i in range(len(reg_ids)):
            detail_cursor = connection.cursor()
            cursor.callproc(
                "get_approved_student_full_details_proc",
                [int(reg_ids[i]), detail_cursor]
            )
            student_row = detail_cursor.fetchone()
            detail_cursor.close()

            if student_row:
                mobile_number = student_row[20]
                student_name = f"{student_row[11] or ''} {student_row[12] or ''} {student_row[13] or ''}".strip()
                send_result_sms(mobile_number, student_name)

        flash("Results saved successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error saving results: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for(
        'admin.marks_results',
        program_id=program_id,
        program_name=program_name,
        department_id=department_id,
        department_name=department_name,
        year_no=year_no,
        semester_no=semester_no,
        course_id=course_id,
        course_code=course_code,
        course_title=course_title
    ))
   
   
@admin_bp.route('/admin/reports', methods=['GET'])
def reports_page():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    prog_cursor = connection.cursor()
    cursor.callproc("get_programs_proc", [prog_cursor])
    programs = prog_cursor.fetchall()

    return render_template(
        "admin_reports.html",
        programs=programs,
        departments=[],
        years=[],
        semesters=[],
        students=[],
        selected_program_id='',
        selected_department_id='',
        selected_year='',
        selected_semester=''
    )   
  
  
  
@admin_bp.route('/admin/get_departments/<program_type>', methods=['GET'])
def get_departments(program_type):
    if not session.get('admin_logged_in'):
        return jsonify({"departments": [], "error": "Unauthorized"}), 403

    connection = None
    cursor = None
    out_cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()
        out_cursor = connection.cursor()

        print("PROGRAM TYPE RECEIVED =", program_type)

        cursor.callproc("get_departments_by_program_proc", [program_type, out_cursor])

        departments = []
        for row in out_cursor:
            departments.append({
                "id": row[0],
                "name": row[1]
            })

        print("DEPARTMENTS RETURNED =", departments)

        return jsonify({"departments": departments})

    except Exception as e:
        print("Error loading departments:", e)
        return jsonify({"departments": [], "error": str(e)}), 500

    finally:
        if out_cursor:
            out_cursor.close()
        if cursor:
            cursor.close()
        if connection:
            connection.close()



@admin_bp.route('/admin/load_students', methods=['POST'])
def load_students():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    program_id = request.form.get('program_id')
    program_name = request.form.get('program_name')
    department_id = request.form.get('department_id')
    department_name = request.form.get('department_name')
    year = request.form.get('year')
    semester = request.form.get('semester')

    connection = None
    cursor = None
    prog_cursor = None
    dept_cursor = None
    out_cursor = None

    programs = []
    departments = []
    students = []

    try:
        connection = get_connection()
        cursor = connection.cursor()

        # 1. Load programs again
        prog_cursor = connection.cursor()
        cursor.callproc("get_programs_proc", [prog_cursor])
        programs = prog_cursor.fetchall()

        # 2. Load departments again for selected program
        if program_name:
            dept_cursor = connection.cursor()
            cursor.callproc("get_departments_by_program_proc", [program_name, dept_cursor])
            departments = dept_cursor.fetchall()

        # 3. Load students
        if program_name and department_name and year and semester:
            print("program_name =", program_name)
            print("department_name =", department_name)
            print("semester =", semester)
            print("year =", year)
            out_cursor = connection.cursor()
            cursor.callproc(
    "get_students_report_proc",
    [program_name, department_name, int(year), int(semester), out_cursor]
)
            students = out_cursor.fetchall()

        return render_template(
            "admin_reports.html",
            programs=programs,
            departments=departments,
            years=[],
            semesters=[],
            students=students,
            selected_program_id=program_id,
            selected_program_name=program_name,
            selected_department_id=department_id,
            selected_department_name=department_name,
            selected_year=year,
            selected_semester=semester
        )

    except Exception as e:
        print("Error loading students:", e)
        flash(f"Error loading students: {str(e)}", "error")
        return render_template(
            "admin_reports.html",
            programs=programs,
            departments=departments,
            years=[],
            semesters=[],
            students=[],
            selected_program_id=program_id,
            selected_program_name=program_name,
            selected_department_id=department_id,
            selected_department_name=department_name,
            selected_year=year,
            selected_semester=semester
        )

    finally:
        if out_cursor:
            out_cursor.close()
        if dept_cursor:
            dept_cursor.close()
        if prog_cursor:
            prog_cursor.close()
        if cursor:
            cursor.close()
        if connection:
            connection.close()
        
        
@admin_bp.route('/admin/promote_student', methods=['POST'])
def promote_single_student():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    approved_id = request.form.get('approved_id')
    program_id = request.form.get('program_id')
    program_name = request.form.get('program_name')
    department_id = request.form.get('department_id')
    department_name = request.form.get('department_name')
    year = request.form.get('year')
    semester = request.form.get('semester')

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc("promote_single_student_proc", [int(approved_id)])
        connection.commit()
        flash("Student promoted successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error promoting student: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for(
        'admin.reports_page_after_action',
        program_id=program_id,
        program_name=program_name,
        department_id=department_id,
        department_name=department_name,
        year=year,
        semester=semester
    ))
      
      
@admin_bp.route('/admin/promote_all_students', methods=['POST'])
def promote_all_students():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    program_id = request.form.get('program_id')
    program_name = request.form.get('program_name')
    department_id = request.form.get('department_id')
    department_name = request.form.get('department_name')
    year = request.form.get('year')
    semester = request.form.get('semester')

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc(
            "promote_all_students_proc",
             [program_name, department_name, int(year), int(semester)]
        )
        connection.commit()
        flash("All students promoted successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error promoting all students: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for(
        'admin.reports_page_after_action',
        program_id=program_id,
        program_name=program_name,
        department_id=department_id,
        department_name=department_name,
        year=year,
        semester=semester
    ))                
    

@admin_bp.route('/admin/reports/reload', methods=['GET'])
def reports_page_after_action():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    program_id = request.args.get('program_id')
    program_name = request.args.get('program_name')
    department_id = request.args.get('department_id')
    department_name = request.args.get('department_name')
    year = request.args.get('year')
    semester = request.args.get('semester')

    connection = None
    cursor = None
    prog_cursor = None
    dept_cursor = None
    out_cursor = None

    programs = []
    departments = []
    students = []

    try:
        connection = get_connection()
        cursor = connection.cursor()

        prog_cursor = connection.cursor()
        cursor.callproc("get_programs_proc", [prog_cursor])
        programs = prog_cursor.fetchall()

        if program_name:
            dept_cursor = connection.cursor()
            cursor.callproc("get_departments_by_program_proc", [program_name, dept_cursor])
            departments = dept_cursor.fetchall()

        if program_name and department_name and year and semester:
            out_cursor = connection.cursor()
            cursor.callproc(
                "get_students_report_proc",
                [program_name, department_name, int(year), int(semester), out_cursor]
            )
            students = out_cursor.fetchall()

        return render_template(
            "admin_reports.html",
            programs=programs,
            departments=departments,
            years=[],
            semesters=[],
            students=students,
            selected_program_id=program_id,
            selected_program_name=program_name,
            selected_department_id=department_id,
            selected_department_name=department_name,
            selected_year=year,
            selected_semester=semester
        )

    finally:
        if out_cursor:
            out_cursor.close()
        if dept_cursor:
            dept_cursor.close()
        if prog_cursor:
            prog_cursor.close()
        if cursor:
            cursor.close()
        if connection:
            connection.close()
 
 
@admin_bp.route('/faculty', methods=['GET'])
def faculty_page():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    connection = get_connection()
    cursor = connection.cursor()

    programs = []
    faculty_list = []

    try:
        prog_cursor = connection.cursor()
        cursor.callproc("get_programs_proc", [prog_cursor])
        programs = prog_cursor.fetchall()
        prog_cursor.close()

        fac_cursor = connection.cursor()
        cursor.callproc("get_all_faculty_proc", [fac_cursor])
        faculty_list = fac_cursor.fetchall()
        fac_cursor.close()

        return render_template(
            "admin_faculty.html",
            programs=programs,
            departments=[],
            courses=[],
            faculty_list=faculty_list
        )

    finally:
        cursor.close()
        connection.close()         
        
        
@admin_bp.route('/admin/get_courses/<int:department_id>', methods=['GET'])
def get_courses(department_id):
    if not session.get('admin_logged_in'):
        return jsonify({"courses": [], "error": "Unauthorized"}), 403

    connection = None
    cursor = None
    out_cursor = None

    try:
        connection = get_connection()
        cursor = connection.cursor()
        out_cursor = connection.cursor()

        cursor.callproc("get_courses_by_department_proc", [department_id, out_cursor])

        courses = []
        for row in out_cursor:
            courses.append({
                "id": row[0],
                "code": row[1],
                "title": row[2]
            })

        return jsonify({"courses": courses})

    except Exception as e:
        print("Error loading courses:", e)
        return jsonify({"courses": [], "error": str(e)}), 500

    finally:
        if out_cursor:
            out_cursor.close()
        if cursor:
            cursor.close()
        if connection:
            connection.close()         
            
@admin_bp.route('/add_faculty', methods=['POST'])
def add_faculty():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin.admin_login_page'))

    faculty_name = request.form.get('faculty_name')
    qualification = request.form.get('qualification')
    designation = request.form.get('designation')

    program_id = request.form.get('program_id')
    program_type = request.form.get('program_type')

    department_id = request.form.get('department_id')
    department_name = request.form.get('department_name')

    course_id = request.form.get('course_id')
    course_code = request.form.get('course_code')
    course_title = request.form.get('course_title')

    area_of_research = request.form.get('area_of_research')

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.callproc(
            "add_faculty_proc",
            [
                faculty_name,
                qualification,
                designation,
                int(program_id) if program_id else None,
                program_type,
                int(department_id) if department_id else None,
                department_name,
                int(course_id) if course_id else None,
                course_code if course_code else None,
                course_title if course_title else None,
                area_of_research
            ]
        )

        connection.commit()
        flash("Faculty added successfully.", "success")

    except Exception as e:
        connection.rollback()
        flash(f"Error: {str(e)}", "error")

    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('admin.faculty_page')) 