from contextlib import contextmanager

import mysql.connector
from flask import current_app, g
from mysql.connector import IntegrityError, errorcode


def get_db():
    if "db" not in g:
        g.db = mysql.connector.connect(
            **current_app.config["DB_CONFIG"],
            autocommit=True,
        )
    return g.db


def close_db(error=None):
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_app(app):
    app.teardown_appcontext(close_db)


@contextmanager
def get_cursor():
    cursor = get_db().cursor(dictionary=True, buffered=True)
    try:
        yield cursor
    finally:
        cursor.close()


def query(sql, params=()):
    with get_cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def query_one(sql, params=()):
    with get_cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


def execute(sql, params=()):
    with get_cursor() as cursor:
        cursor.execute(sql, params)
        return cursor.rowcount


def insert_unique(sql, params):
    try:
        execute(sql, params)
    except IntegrityError as error:
        if error.errno != errorcode.ER_DUP_ENTRY:
            raise
        return False
    return True


def get_phase():
    row = query_one("SELECT value_ FROM Meta WHERE key_ = 'phase'")
    return row["value_"] if row else "idle"


@contextmanager
def transaction():
    connection = get_db()
    connection.start_transaction()
    try:
        yield
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def set_phase(phase):
    execute("UPDATE Meta SET value_ = %s WHERE key_ = 'phase'", (phase,))


def reset_game():
    with transaction():
        execute("DELETE FROM User_question_answers")
        execute("DELETE FROM Questions")
        execute("DELETE FROM Users")
        set_phase("idle")


def add_user(user_name):
    return insert_unique("INSERT INTO Users (user_name, correct_answers) VALUES (%s, 0)", (user_name,))


def has_user(user_name):
    return query_one("SELECT 1 FROM Users WHERE user_name = %s", (user_name,)) is not None


def add_question(question, correct_answer, wrong_answer1, wrong_answer2):
    return insert_unique(
        """
        INSERT INTO Questions (question, correct_answer, wrong_answer1, wrong_answer2)
        VALUES (%s, %s, %s, %s)
        """,
        (question, correct_answer, wrong_answer1, wrong_answer2),
    )


def has_questions():
    return query_one("SELECT 1 FROM Questions LIMIT 1") is not None


def get_unanswered_question(user_name, preferred_id):
    return query_one(
        """
        SELECT q.id, q.question, q.correct_answer, q.wrong_answer1, q.wrong_answer2
        FROM Questions AS q
        WHERE NOT EXISTS (
            SELECT 1 FROM User_question_answers AS a WHERE a.user_name = %s AND a.id = q.id
        )
        ORDER BY (q.id = %s) DESC, RAND()
        LIMIT 1
        """,
        (user_name, preferred_id),
    )


def record_answer(user_name, question_id):
    with transaction():
        if insert_unique("INSERT INTO User_question_answers (user_name, id) VALUES (%s, %s)", (user_name, question_id)):
            execute("UPDATE Users SET correct_answers = correct_answers + 1 WHERE user_name = %s", (user_name,))


def get_score(user_name):
    row = query_one("SELECT correct_answers FROM Users WHERE user_name = %s", (user_name,))
    return row["correct_answers"] if row else 0


def get_scores():
    return query("SELECT user_name, correct_answers FROM Users ORDER BY correct_answers DESC")
