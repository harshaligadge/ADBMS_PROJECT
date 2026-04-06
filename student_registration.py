from flask import Blueprint, render_template, request
from db import get_connection
from werkzeug.security import generate_password_hash
import re

registration_bp = Blueprint('registration', __name__)

@registration_bp.route('/register')
def register():
    return render_template("register.html")


@registration_bp.route('/register_student', methods=['POST'])
def register_student():
    password = request.form['password']
    confirm_password = request.form['confirm_password']

    pattern = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&]).{8,}$'

    if not re.match(pattern, password):
        return "Password does not meet security requirements"

    if password != confirm_password:
        return "Passwords do not match"

    password_hash = generate_password_hash(password)

    connection = get_connection()
    cursor = connection.cursor()

    try:
        out_student_id = cursor.var(int)
        out_enrollment_no = cursor.var(str)

        data = [
            request.form['program_type'],
            request.form['program'],
            request.form['program_title'],
            request.form['allotment_category'],
            request.form['candidate_category'],
            request.form['admission_quota'],

            request.form['title'],
            request.form['first_name'],
            request.form['middle_name'],
            request.form['last_name'],
            request.form['student_name_exam'],
            request.form['father_name'],
            request.form['mother_name'],
            request.form['gender'],
            request.form['blood_group'],
            request.form['dob'],
            request.form['mobile_number'],
            request.form['email_id'],
            request.form['aadhaar_no'],
            request.form['apaar_id'],
            request.form['nationality'],

            request.form['perm_address'],
            request.form['perm_country'],
            request.form['perm_state'],
            request.form['perm_city'],
            request.form['perm_pin'],

            request.form['corr_address'],
            request.form['corr_country'],
            request.form['corr_state'],
            request.form['corr_city'],
            request.form['corr_pin'],

            password_hash,

            out_student_id,
            out_enrollment_no
        ]

        cursor.callproc("register_student_proc", data)
        connection.commit()

        student_id = out_student_id.getvalue()
        enrollment_no = out_enrollment_no.getvalue()

        return f"""
        <script>
        alert("Registration Successful!  \\nStudent ID: {student_id}\\nEnrollment No: {enrollment_no}\\n Note Down for future Reference");
        window.location.href = "/";
        </script>
        """

    except Exception as e:
        connection.rollback()
        return f"Error: {str(e)}"

    finally:
        cursor.close()
        connection.close()