# 

from flask import Flask, redirect, url_for
from student_registration import registration_bp
from admin import admin_bp
from student import student_bp

app = Flask(__name__)
app.secret_key = "mysecretkey123"

app.register_blueprint(registration_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(student_bp)


@app.route('/')
def home():
    return redirect(url_for('student.student_login_page'))


if __name__ == '__main__':
    app.run(debug=True)