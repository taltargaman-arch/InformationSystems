import os
import random
from datetime import timedelta

import mysql.connector
from flask import Flask, abort, redirect, render_template, request, session, url_for
from flask_session import Session

import db

# Database settings come from environment variables. On AWS Elastic Beanstalk the
# RDS_* variables are set automatically when a database is attached to the
# environment, so no password is written in the code (the repository is public).
DB_HOST = os.environ.get("DB_HOST", os.environ.get("RDS_HOSTNAME", "localhost"))
DB_PORT = int(os.environ.get("DB_PORT", os.environ.get("RDS_PORT", "3306")))
DB_USER = os.environ.get("DB_USER", os.environ.get("RDS_USERNAME", "root"))
DB_PASSWORD = os.environ.get("DB_PASSWORD", os.environ.get("RDS_PASSWORD", "root"))
DB_NAME = os.environ.get("DB_NAME", "trivia")

application = Flask(__name__)

session_dir = os.path.join(os.getcwd(), "flask_session_data")
if not os.path.exists(session_dir):
    os.makedirs(session_dir)

application.config.update(
    SESSION_TYPE="filesystem",
    SESSION_FILE_DIR=session_dir,
    SESSION_PERMANENT=True,
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
    SESSION_REFRESH_EACH_REQUEST=True,
    SESSION_COOKIE_SECURE=False,
    DB_CONFIG={
        "host": DB_HOST,
        "port": DB_PORT,
        "user": DB_USER,
        "password": DB_PASSWORD,
        "database": DB_NAME,
    },
)
Session(application)
db.init_app(application)


def current_player():
    user_name = session.get("user_name")
    if not user_name:
        return None
    if db.has_user(user_name):
        return user_name

    session.pop("user_name", None)
    session.pop("question_id", None)
    session.pop("answer_error", None)
    return None


@application.errorhandler(404)
def invalid_route(error):
    return redirect(url_for("home_page"))


@application.route("/", methods=["GET", "POST"])
def home_page():
    user_name = current_player()
    if user_name:
        phase = db.get_phase()
        if phase == "started":
            return redirect(url_for("play"))
        if phase == "ended":
            return redirect(url_for("results"))
        return render_template("wait.html", name=user_name)

    if request.method == "POST":
        user_name = request.form["user_name"].strip()
        phase = db.get_phase()
        if phase == "ended":
            return redirect(url_for("results"))
        if not db.add_user(user_name):
            return render_template("name.html", error="That name is already in use.")

        session["user_name"] = user_name
        return redirect(url_for("play" if phase == "started" else "add_question"))

    return render_template("name.html")


@application.route("/add_question", methods=["GET", "POST"])
def add_question():
    phase = db.get_phase()
    if phase != "idle" or not current_player():
        return redirect(url_for("home_page"))

    if request.method == "POST":
        fields = ("question", "answer1", "answer2", "answer3")
        question, *answers = (request.form[field].strip() for field in fields)
        if not db.add_question(question, *answers):
            return render_template("add.html", error="That question already exists.")
        return redirect(url_for("home_page"))

    return render_template("add.html")


@application.route("/play", methods=["GET", "POST"])
def play():
    phase = db.get_phase()
    user_name = current_player()
    if phase != "started" or not user_name:
        return redirect(url_for("home_page"))

    if request.method == "POST":
        question_id = request.form.get("q_id", type=int)
        if question_id is None or question_id != session.get("question_id"):
            return redirect(url_for("play"))

        question = db.get_unanswered_question(user_name, question_id)
        if not question or question["id"] != question_id:
            return redirect(url_for("play"))

        if request.form.get("choice") == question["correct_answer"]:
            db.record_answer(user_name, question_id)
            session.pop("question_id", None)
            session.pop("answer_error", None)
        else:
            session["answer_error"] = "Wrong answer, try again!"
        return redirect(url_for("play"))

    question = db.get_unanswered_question(user_name, session.get("question_id"))
    if not question:
        session.pop("question_id", None)
        session.pop("answer_error", None)
        return render_template("done.html", score=db.get_score(user_name))

    session["question_id"] = question["id"]
    answers = [question["correct_answer"], question["wrong_answer1"], question["wrong_answer2"]]
    random.shuffle(answers)
    return render_template(
        "play.html",
        q_id=question["id"],
        q=question,
        answers=answers,
        error_msg=session.pop("answer_error", None),
    )


@application.route("/results")
def results():
    phase = db.get_phase()
    if phase != "ended":
        return redirect(url_for("home_page"))
    return render_template("results.html", scores=db.get_scores())


@application.route("/admin", methods=["GET", "POST"])
def admin():
    phase = db.get_phase()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "start":
            if phase != "idle":
                message = "Reset the game before starting a new round." if phase == "ended" else "The game is already running."
            elif not db.has_questions():
                message = "Add at least one question before starting the game."
            else:
                db.set_phase("started")
                message = "Game started."
        elif action == "end":
            if phase == "started":
                db.set_phase("ended")
                message = "Game ended. Showing results."
            else:
                message = "Only a running game can be ended."
        elif action == "reset":
            db.reset_game()
            message = "Game reset."
        else:
            abort(400, "Unknown game action.")

        session["admin_message"] = message
        return redirect(url_for("admin"))

    return render_template(
        "admin.html",
        phase=phase,
        msg=session.pop("admin_message", None),
    )


@application.route("/setup_db")
def setup_db():
    try:
        with open('triviaDB.sql', 'r') as f:
            sql_script = f.read()
        # Connect without choosing a database: the SQL file creates the "trivia" database itself.
        connection = mysql.connector.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD, autocommit=True
        )
        cursor = connection.cursor()
        try:
            for result in cursor.execute(sql_script, multi=True):
                pass
        finally:
            cursor.close()
            connection.close()
        return "Success! Tables created from triviaDB.sql."
    except Exception as e:
        return f"Error running SQL file: {str(e)}"


if __name__ == "__main__":
    application.run()
