from flask import (Flask, render_template, request, redirect, url_for, session, flash)

import mysql.connector
from mysql.connector import Error

from argon2 import PasswordHasher
from argon2.exceptions import (VerifyMismatchError, VerificationError)

import uuid
# from functools import wraps

# from flask import jsonify

from config import Config

# Flask Configuration
app = Flask(__name__)
app.config.from_object(Config)


# =========================================================
# NEW SESSION COOKIE FOR EACH SERVER START
# =========================================================
# Prevents an old browser login session from being reused
# when you restart Flask during development.
app.config["SESSION_COOKIE_NAME"] = (
    "fortivault_session_" + uuid.uuid4().hex
)


# Argon2 password hasher
password_hasher = PasswordHasher()

# Maximum incorrect login attempts
MAX_LOGIN_ATTEMPTS = 3


# Database Connection
def get_db():

    try:

        connection = mysql.connector.connect(
            host=app.config["DB_HOST"],
            port=app.config["DB_PORT"],
            user=app.config["DB_USER"],
            password=app.config["DB_PASSWORD"],
            database=app.config["DB_NAME"],
        )

        print("✅ Flask database connection successful!")

        return connection

    except Error as error:

        print("❌ Flask database connection error:", error)

        return None


# Home
@app.route("/")
def index():

    if "user_id" in session:

        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# Register
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()

        email = request.form.get("email", "").strip()

        password = request.form.get("password", "")

        confirm_password = request.form.get("confirm_password", "")

        # Check Required Fields

        if not username or not email or not password:

            flash("All fields are required.", "error")

            return redirect(url_for("register"))

        # CHECK USERNAME LENGTH

        if len(username) < 3:

            flash("Username must contain at least 3 characters.", "error")

            return redirect(url_for("register"))

        # Check password length
        if len(password) < 8:

            flash("Password must contain at least 8 characters.", "error")

            return redirect(url_for("register"))

        # check password match
        if password != confirm_password:

            flash("Passwords do not match.", "error")

            return redirect(url_for("register"))

        #  Database Connection
        connection = get_db()

        if connection is None:

            flash("Database connection failed.", "error")

            return redirect(url_for("register"))

        cursor = connection.cursor(dictionary=True)

        try:

            # Check Username/Email
            cursor.execute(
                """
                SELECT id
                FROM users
                WHERE username = %s
                   OR email = %s
                """,
                (username, email),
            )

            existing_user = cursor.fetchone()

            if existing_user:

                flash("Username or email already exists.", "error")

                return redirect(url_for("register"))

            # Hash password with Argon2
            password_hash = password_hasher.hash(password)

            # create user
            cursor.execute(
                """
                INSERT INTO users
                (
                    username,
                    email,
                    password_hash,
                    failed_attempts,
                    account_locked
                )
                VALUES (%s, %s, %s,0,FALSE)
                """,
                (username, email, password_hash),
            )

            connection.commit()

            flash("Registration successful. You can now log in.", "success")

            return redirect(url_for("login"))

        except Error as error:

            connection.rollback()

            print("Registration error:", error)

            flash("Registration failed.", "error")

            return redirect(url_for("register"))

        finally:

            cursor.close()

            connection.close()

    return render_template("register.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()

        password = request.form.get("password", "")

        # Check Required fields
        if not username or not password:

            flash("Username and password are required.", "error")

            return redirect(url_for("login"))

        # Database Connection
        connection = get_db()

        if connection is None:

            flash("Database connection failed.", "error")

            return redirect(url_for("login"))

        cursor = connection.cursor(dictionary=True)

        try:

            # Find User
            cursor.execute(
                """
                SELECT 
                    id,
                    username,
                    email,
                    password_hash,
                    failed_attempts,
                    account_locked
                FROM users
                WHERE username = %s
                """,
                (username,),
            )

            user = cursor.fetchone()

            ip_address = request.remote_addr

            user_agent = request.headers.get("User-Agent", "")

            # User doesnot exist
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
                    (username, ip_address, user_agent),
                )

                connection.commit()

                flash("Invalid username or password.", "error")

                return redirect(url_for("login"))

            # Account Already Locked
            if user["account_locked"]:

                flash("This account is locked because of suspicious activity.", "error")

                return redirect(url_for("login"))

            # Verify Argon2 password
            try:

                password_hasher.verify(user["password_hash"], password)

                # Password Correct
                cursor.execute(
                    """
                    UPDATE users
                    SET failed_attempts = 0
                    WHERE id = %s
                    """,
                    (user["id"],),
                )

                # Record Successful login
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
                    (user["id"], username, ip_address, user_agent),
                )

                # Record security event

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
                    (user["id"], "LOGIN_SUCCESS", "Successful authentication.", "LOW"),
                )

                connection.commit()

                # Create Session
                session.clear()

                session["user_id"] = user["id"]

                session["username"] = user["username"]

                return redirect(url_for("dashboard"))


            # Password incorrect
            except (VerifyMismatchError, VerificationError):

                failed_attempts = user["failed_attempts"] + 1


                # Three Failed Attempts
                if failed_attempts >= MAX_LOGIN_ATTEMPTS:

                    cursor.execute(
                        """
                        UPDATE users
                        SET
                            failed_attempts = %s,
                            account_locked = TRUE
                        WHERE id = %s
                        """,
                        (failed_attempts, user["id"]),
                    )

                    # Security event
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

                    # Less Than Three Attempts

                else:

                    cursor.execute(
                        """
                        UPDATE users
                        SET failed_attempts = %s
                        WHERE id = %s
                        """,
                        (failed_attempts, user["id"]),
                    )

                    message = (
                        f"Incorrect password. "
                        f"Attempt {failed_attempts} "
                        f"of {MAX_LOGIN_ATTEMPTS}."
                    )


                # Record Failed Login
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
                    (user["id"], username, ip_address, user_agent)
                )

                connection.commit()

                flash(message, "error")

                return redirect(url_for("login"))

        finally:

            cursor.close()

            connection.close()

    return render_template("login.html")


# For chats
@app.route("/chat")
def chat():
    if "user_id" not in session:
        flash("Please login to access Secure Chat.")
        return redirect(url_for("login"))

    return render_template("chat.html")


# =========================================================
# GET FORTIVAULT USERS
# =========================================================

@app.route("/chat/users")
def chat_users():

    # User must be logged in
    if "user_id" not in session:
        return jsonify({
            "error": "Unauthorized. Please login."
        }), 401

    connection = get_db()

    if connection is None:
        return jsonify({
            "error": "Database connection failed."
        }), 500

    cursor = connection.cursor(dictionary=True)

    try:

        current_user_id = session["user_id"]

        cursor.execute(
            """
            SELECT
                id,
                username
            FROM users
            WHERE id != %s
            ORDER BY username ASC
            """,
            (current_user_id,)
        )

        users = cursor.fetchall()

        return jsonify(users), 200

    except Exception as error:

        print("CHAT USERS ERROR:", error)

        return jsonify({
            "error": "Unable to load users.",
            "details": str(error)
        }), 500

    finally:

        cursor.close()
        connection.close()

# send a message
@app.route("/chat/send", methods=["POST"])
def send_message():

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()

    receiver_id = data.get("receiver_id")
    message = data.get("message", "").strip()

    if not receiver_id or not message:
        return jsonify({
            "error": "Receiver and message are required."
        }), 400

    sender_id = session["user_id"]

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id
        FROM users
        WHERE id = %s
    """, (receiver_id,))

    receiver = cursor.fetchone()

    if not receiver:
        cursor.close()
        conn.close()

        return jsonify({
            "error": "User does not exist."
        }), 404

    # Temporary storage
    # We will connect this to your FortiVault encryption module next.
    encrypted_message = message

    cursor.execute("""
        INSERT INTO messages
        (
            sender_id,
            receiver_id,
            encrypted_message
        )
        VALUES (%s, %s, %s)
    """, (
        sender_id,
        receiver_id,
        encrypted_message
    ))

    conn.commit()

    cursor.close()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Message sent."
    })


# Get conversation
@app.route("/chat/messages/<int:user_id>")
def get_messages(user_id):

    if "user_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    current_user = session["user_id"]

    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            m.id,
            m.sender_id,
            m.receiver_id,
            m.encrypted_message,
            m.sent_at,
            m.read_at,
            u.username AS sender_username
        FROM messages m
        JOIN users u
            ON m.sender_id = u.id
        WHERE
            (m.sender_id = %s AND m.receiver_id = %s)
            OR
            (m.sender_id = %s AND m.receiver_id = %s)
        ORDER BY m.sent_at ASC
    """, (
        current_user,
        user_id,
        user_id,
        current_user
    ))

    messages = cursor.fetchall()

    cursor.close()
    conn.close()

    return jsonify(messages)



# Dashboard
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db()

    files = []

    if connection:

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT
                    id,
                    original_name,
                    file_size,
                    created_at
                FROM vault_files
                WHERE user_id = %s
                ORDER BY created_at DESC
                """,
                (session["user_id"],)
            )

            files = cursor.fetchall()

        finally:

            cursor.close()
            connection.close()

    return render_template("dashboard.html", username=session["username"], files=files)


# Vault
@app.route("/vault")
def vault():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("vault.html", username=session["username"])



# Security
@app.route("/security")
def security():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db()

    events = []

    if connection:

        cursor = connection.cursor(dictionary=True)

        try:

            cursor.execute(
                """
                SELECT
                    event_type,
                    description,
                    severity,
                    created_at
                FROM security_events
                WHERE user_id = %s
                ORDER BY created_at DESC
                LIMIT 20
                """,
                (session["user_id"],),
            )

            events = cursor.fetchall()

        finally:

            cursor.close()
            connection.close()

    return render_template("security.html", username=session["username"], events=events)


# Logout
@app.route("/logout")
def logout():

    session.clear()

    flash("You have been securely logged out.", "success")

    return redirect(url_for("login"))

# Run Application
if __name__ == "__main__":

    app.run(host="127.0.0.1", port=5000, debug=True)
