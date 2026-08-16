from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

import mysql.connector
from mysql.connector import Error

from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError
)

from config import Config


app = Flask(__name__)

app.config.from_object(Config)


password_hasher = PasswordHasher()


MAX_LOGIN_ATTEMPTS = 3


def get_db():

    try:

        connection = mysql.connector.connect(

            host=app.config["DB_HOST"],

            port=app.config["DB_PORT"],

            user=app.config["DB_USER"],

            password=app.config["DB_PASSWORD"],

            database=app.config["DB_NAME"]

        )

        return connection

    except Error as error:

        print("Database connection error:", error)

        return None


@app.route("/")
def index():

    if "user_id" in session:

        return redirect(
            url_for("dashboard")
        )

    return redirect(
        url_for("login")
    )


@app.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        email = request.form.get(
            "email",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        confirm_password = request.form.get(
            "confirm_password",
            ""
        )

        if not username or not email or not password:

            flash(
                "All fields are required.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        if password != confirm_password:

            flash(
                "Passwords do not match.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        if len(password) < 8:

            flash(
                "Password must contain at least 8 characters.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        connection = get_db()

        if connection is None:

            flash(
                "Database connection failed.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        cursor = connection.cursor(
            dictionary=True
        )

        try:

            cursor.execute(
                """
                SELECT id
                FROM users
                WHERE username = %s
                   OR email = %s
                """,
                (
                    username,
                    email
                )
            )

            existing_user = cursor.fetchone()

            if existing_user:

                flash(
                    "Username or email already exists.",
                    "error"
                )

                return redirect(
                    url_for("register")
                )

            password_hash = password_hasher.hash(
                password
            )

            cursor.execute(
                """
                INSERT INTO users
                (
                    username,
                    email,
                    password_hash
                )
                VALUES (%s, %s, %s)
                """,
                (
                    username,
                    email,
                    password_hash
                )
            )

            connection.commit()

            flash(
                "Registration successful. You can now log in.",
                "success"
            )

            return redirect(
                url_for("login")
            )

        except Error as error:

            connection.rollback()

            print(
                "Registration error:",
                error
            )

            flash(
                "Registration failed.",
                "error"
            )

            return redirect(
                url_for("register")
            )

        finally:

            cursor.close()

            connection.close()

    return render_template(
        "register.html"
    )


@app.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        if not username or not password:

            flash(
                "Username and password are required.",
                "error"
            )

            return redirect(
                url_for("login")
            )

        connection = get_db()

        if connection is None:

            flash(
                "Database connection failed.",
                "error"
            )

            return redirect(
                url_for("login")
            )

        cursor = connection.cursor(
            dictionary=True
        )

        try:

            cursor.execute(
                """
                SELECT *
                FROM users
                WHERE username = %s
                """,
                (username,)
            )

            user = cursor.fetchone()

            ip_address = request.remote_addr

            user_agent = request.headers.get(
                "User-Agent"
            )

            if not user:

                cursor.execute(
                    """
                    INSERT INTO login_attempts
                    (
                        user_id,
                        username,
                        success,
                        ip_address,
                        user_agent
                    )
                    VALUES
                    (
                        NULL,
                        %s,
                        FALSE,
                        %s,
                        %s
                    )
                    """,
                    (
                        username,
                        ip_address,
                        user_agent
                    )
                )

                connection.commit()

                flash(
                    "Invalid username or password.",
                    "error"
                )

                return redirect(
                    url_for("login")
                )

            if user["account_locked"]:

                flash(
                    "This account is locked because of suspicious activity.",
                    "error"
                )

                return redirect(
                    url_for("login")
                )

            try:

                password_hasher.verify(
                    user["password_hash"],
                    password
                )

                cursor.execute(
                    """
                    UPDATE users
                    SET failed_attempts = 0
                    WHERE id = %s
                    """,
                    (user["id"],)
                )

                cursor.execute(
                    """
                    INSERT INTO login_attempts
                    (
                        user_id,
                        username,
                        success,
                        ip_address,
                        user_agent
                    )
                    VALUES
                    (
                        %s,
                        %s,
                        TRUE,
                        %s,
                        %s
                    )
                    """,
                    (
                        user["id"],
                        username,
                        ip_address,
                        user_agent
                    )
                )

                connection.commit()

                session.clear()

                session["user_id"] = user["id"]

                session["username"] = user["username"]

                return redirect(
                    url_for("dashboard")
                )

            except (
                VerifyMismatchError,
                VerificationError
            ):

                failed_attempts = (
                    user["failed_attempts"] + 1
                )

                if failed_attempts >= MAX_LOGIN_ATTEMPTS:

                    cursor.execute(
                        """
                        UPDATE users
                        SET
                            failed_attempts = %s,
                            account_locked = TRUE
                        WHERE id = %s
                        """,
                        (
                            failed_attempts,
                            user["id"]
                        )
                    )

                    cursor.execute(
                        """
                        INSERT INTO security_events
                        (
                            user_id,
                            event_type,
                            description,
                            severity
                        )
                        VALUES
                        (
                            %s,
                            %s,
                            %s,
                            %s
                        )
                        """,
                        (
                            user["id"],
                            "INTRUSION_LOCKDOWN",
                            "Three consecutive failed authentication attempts detected.",
                            "CRITICAL"
                        )
                    )

                    message = (
                        "Three incorrect attempts detected. "
                        "Your FortiVault account has been locked."
                    )

                else:

                    cursor.execute(
                        """
                        UPDATE users
                        SET failed_attempts = %s
                        WHERE id = %s
                        """,
                        (
                            failed_attempts,
                            user["id"]
                        )
                    )

                    message = (
                        f"Incorrect password. "
                        f"Attempt {failed_attempts} "
                        f"of {MAX_LOGIN_ATTEMPTS}."
                    )

                cursor.execute(
                    """
                    INSERT INTO login_attempts
                    (
                        user_id,
                        username,
                        success,
                        ip_address,
                        user_agent
                    )
                    VALUES
                    (
                        %s,
                        %s,
                        FALSE,
                        %s,
                        %s
                    )
                    """,
                    (
                        user["id"],
                        username,
                        ip_address,
                        user_agent
                    )
                )

                connection.commit()

                flash(
                    message,
                    "error"
                )

                return redirect(
                    url_for("login")
                )

        finally:

            cursor.close()

            connection.close()

    return render_template(
        "login.html"
    )


@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:

        return redirect(
            url_for("login")
        )

    return render_template(
        "dashboard.html",
        username=session["username"]
    )


@app.route("/logout")
def logout():

    session.clear()

    flash(
        "You have been securely logged out.",
        "success"
    )

    return redirect(
        url_for("login")
    )


if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )