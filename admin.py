from flask import Blueprint, render_template, request, redirect, url_for, session,flash
from db import get_connection
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime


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
    selected_year = request.args.get('current_year', '')

    connection = get_connection()
    cursor = connection.cursor()

    departments = []
    students = []

    try:

       if selected_program:
           dept_cursor = connection.cursor()
           cursor.callproc("get_student_tab_departments_proc", [selected_program, dept_cursor])
           departments = dept_cursor.fetchall()
           print("Departments:", departments)
           dept_cursor.close()

    # students filter block here

       if selected_program and selected_department and selected_year:
           print("Selected program:", selected_program)
           print("Selected department:", selected_department)
           print("Selected year:", selected_year)

           student_cursor = connection.cursor()

           cursor.callproc(
            "get_approved_students_by_filter_proc",
            [selected_program, selected_department, int(selected_year), student_cursor]
        )

           students = student_cursor.fetchall()
           print("Students:", students)

           student_cursor.close()

       return render_template(
            "students_section.html",
            selected_program=selected_program,
            selected_department=selected_department,
            selected_year=selected_year,
            departments=departments,
            students=students
        )

    finally:
        cursor.close()
        connection.close()














# @admin_bp.route('/students_section/view/<int:student_id>')
# def view_approved_student(student_id):
#     if not session.get('admin_logged_in'):
#         return redirect(url_for('admin.admin_login_page'))

#     connection = get_connection()
#     cursor = connection.cursor()

#     try:
#         detail_cursor = connection.cursor()
#         cursor.callproc("get_student_full_details_proc", [student_id, detail_cursor])
#         student = detail_cursor.fetchone()
#         detail_cursor.close()

#         if not student:
#             flash("Student not found.", "error")
#             return redirect(url_for('admin.students_section'))

#         course_cursor = connection.cursor()
#         cursor.callproc("get_student_registered_courses_proc", [student_id, course_cursor])
#         registered_courses = course_cursor.fetchall()
#         course_cursor.close()

#         return render_template(
#             "student_courses_detail.html",
#             student=student,
#             registered_courses=registered_courses
#         )

#     finally:
#         cursor.close()
#         connection.close()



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

        all_course_cursor = connection.cursor()
        cursor.callproc("get_student_all_semester_courses_proc", [reg_id, all_course_cursor])
        all_courses = all_course_cursor.fetchall()
        all_course_cursor.close()

        semester_courses = []
        if selected_semester:
            sem_cursor = connection.cursor()
            cursor.callproc("get_student_courses_by_semester_proc", [reg_id, selected_semester, sem_cursor])
            semester_courses = sem_cursor.fetchall()
            sem_cursor.close()

        return render_template(
            "student_courses_detail.html",
            student=student,
            all_courses=all_courses,
            semester_courses=semester_courses,
            selected_semester=selected_semester,
            reg_id=reg_id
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

        mobile_number = student[19]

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