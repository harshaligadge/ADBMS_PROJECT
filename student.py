from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from db import get_connection

student_bp = Blueprint('student', __name__)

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
    academic_year = request.form.get("academic_year")
    session_type = request.form.get("session_type")

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc(
            "student_login_proc",
            [login_id, password, academic_year, session_type, out_cursor]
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
        session['student_academic_year'] = student[39]   # ACADEMIC_YEAR
        session['student_session_type'] = student[41]    # SESSION_TYPE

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

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_cursor = connection.cursor()
        cursor.callproc("get_student_dashboard_details_proc", [reg_id, out_cursor])
        student = out_cursor.fetchone()
        out_cursor.close()

        if not student:
            flash("Student record not found.", "error")
            return redirect(url_for('student.student_login_page'))

        modules = [
            {"title": "Examination", "subtitle1": "Exam related", "subtitle2": "Masters & details", "icon": "📝"},
            {"title": "Registration Management", "subtitle1": "Student registration", "subtitle2": "details", "icon": "🧾"},
            {"title": "Fee Management", "subtitle1": "Helps you in Fee", "subtitle2": "Management", "icon": "💳"},
            {"title": "Faculty Advisor", "subtitle1": "Faculty Advisor", "subtitle2": "Management", "icon": "👨‍🏫"},
            {"title": "Hostel Management", "subtitle1": "Hostel Management", "subtitle2": "for managing the hostel", "icon": "🏠"},
            {"title": "Election Management", "subtitle1": "Election", "subtitle2": "management", "icon": "👥"},
            {"title": "Feedback", "subtitle1": "Student Feedback", "subtitle2": "Forms", "icon": "💬"}
        ]

        return render_template(
            "student_dashboard.html",
            student=student,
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