from flask import Flask, render_template, request, redirect, session, jsonify
import random, smtplib, ssl, sqlite3, os, uuid
from email.mime.text import MIMEText
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "your_secret_key_here"

# ---------------------- MOBILE COMPATIBILITY CONFIG ----------------------
# This logic detects if the app is running on Android and sets a writable path.
if 'PYTHON_SERVICE_ARGUMENT' in os.environ:
    # Path for Android Internal Storage
    base_path = os.environ['PYTHON_SERVICE_ARGUMENT']
else:
    # Path for Local PC Development
    base_path = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(base_path, "users.db")
UPLOAD_FOLDER = os.path.join(base_path, 'static/recordings')

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure the upload folder exists in the writable directory
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# ---------------------- DATABASE ----------------------
def get_db():
    # Use the dynamic DB_PATH defined above
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def create_table():
    con = get_db()
    cur = con.cursor()

    # USERS TABLE
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            first_name TEXT,
            last_name TEXT,
            country TEXT,
            state TEXT,
            address TEXT,
            username TEXT UNIQUE,
            email TEXT UNIQUE,
            password TEXT
        )
    """)

    # RECORDINGS TABLE
    cur.execute("""
        CREATE TABLE IF NOT EXISTS recordings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            email TEXT,
            file_name TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # EMERGENCY CONTACTS TABLE
    cur.execute("""
        CREATE TABLE IF NOT EXISTS emergency_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT,
            name TEXT,
            phone TEXT,
            relation TEXT,
            contact_email TEXT
        )
    """)

    con.commit()
    con.close()

# Initialize Database
create_table()

def get_emergency_contacts(email):
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT name, phone, contact_email FROM emergency_contacts WHERE user_email=?", (email,))
    contacts = cur.fetchall()
    con.close()
    return contacts

# ---------------------- SEND EMAIL (OTP & ALERTS) ----------------------
def send_email_otp(receiver_email, content):
    sender_email = "crystalcharm1230@gmail.com"
    app_password = "apxx xvza fybo bewm"
    msg = MIMEText(content)
    msg["Subject"] = "Safety Assistant Notification"
    msg["From"] = sender_email
    msg["To"] = receiver_email
    context = ssl.create_default_context()
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender_email, app_password)
            server.sendmail(sender_email, receiver_email, msg.as_string())
    except Exception as e:
        print(f"SMTP Error: {e}")

# ---------------------- AUTH ROUTES ----------------------
@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        username = request.form['username']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])
        address = request.form.get('address')
        country = request.form.get('country')
        state = request.form.get('state')

        try:
            con = get_db()
            cur = con.cursor()
            cur.execute("""
                INSERT INTO users (first_name, last_name, username, email, password, address, country, state) 
                VALUES (?,?,?,?,?,?,?,?)
            """, (first_name, last_name, username, email, password, address, country, state))
            con.commit()
            con.close()
            
            otp = random.randint(100000, 999999)
            session['otp'] = str(otp)
            session['temp_email'] = email
            send_email_otp(email, f"Your verification code is: {otp}")
            return redirect('/otp_verify')
        except sqlite3.IntegrityError:
            return "User already exists"
    return render_template("signup.html")

@app.route('/login')
def login():
    return render_template("login.html")

@app.route('/login_password', methods=['POST'])
def login_password():
    data = request.get_json()
    identifier = data['email']
    password = data['password']
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT * FROM users WHERE email=? OR username=?", (identifier, identifier))
    user = cur.fetchone()
    con.close()
    if user and check_password_hash(user['password'], password):
        session['email'] = user['email']
        return jsonify({"status": "success"})
    return jsonify({"status": "error"})

@app.route('/otp_verify')
def otp_verify():
    return render_template("otp_verify.html")

@app.route('/validate_otp', methods=['POST'])
def validate_otp():
    if request.form['otp'] == session.get('otp'):
        session['email'] = session.get('temp_email')
        return redirect('/home')
    return "Invalid OTP"

# ---------------------- PAGES ----------------------
@app.route('/')
def splash():
    return render_template("splash.html")

@app.route('/welcome')
def welcome():
    return render_template("welcome.html")

@app.route('/response')
def response():
    return render_template("response.html")

@app.route('/reli')
def reli():
    return render_template("reli.html")

@app.route('/start')
def start():
    return render_template("start.html")

@app.route('/skip')
def skip():
    return redirect('/login')

@app.route('/home')
def home():
    if "email" not in session: return redirect('/login')
    return render_template("home.html")

@app.route('/record')
def record():
    if "email" not in session: return redirect('/login')
    return render_template("record.html")

@app.route('/record_history') # Updated to match your URL
def my_recordings():
    if "email" not in session: return redirect('/login')
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT * FROM recordings WHERE email=? ORDER BY timestamp DESC", (session['email'],))
    user_recs = cur.fetchall()
    con.close()
    return render_template("record_history.html", recordings=user_recs) 

# ---------------------- CONTACTS ----------------------
@app.route('/contacts')
def contacts():
    if "email" not in session: return redirect('/login')
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT * FROM emergency_contacts WHERE user_email=?", (session['email'],))
    user_contacts = cur.fetchall()
    con.close()
    return render_template("contacts.html", user_contacts=user_contacts)

@app.route('/add_contact', methods=['POST'])
def add_contact():
    if "email" not in session: return redirect('/login')
    name = request.form['name']
    phone = request.form['phone']
    relation = request.form['relation']
    c_email = request.form.get('contact_email', '') 
    
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM emergency_contacts WHERE user_email=?", (session['email'],))
    if cur.fetchone()[0] >= 5:
        con.close()
        return "Limit reached (Max 5 contacts)"
    
    cur.execute("INSERT INTO emergency_contacts (user_email, name, phone, relation, contact_email) VALUES (?,?,?,?,?)", 
                (session['email'], name, phone, relation, c_email))
    con.commit()
    con.close()
    return redirect('/contacts')

# ---------------------- SAFE ARRIVAL TIMER ROUTE ----------------------
@app.route('/trigger_timer_alert', methods=['POST'])
def trigger_timer_alert():
    if "email" not in session:
        return jsonify({"status": "error"}), 401
    
    user_email = session['email']
    data = request.get_json()
    lat = data.get('lat', 'Unknown')
    lon = data.get('lon', 'Unknown')
    
    contacts = get_emergency_contacts(user_email)
    
    if contacts:
        map_link = f"https://www.google.com/maps?q={lat},{lon}"
        alert_body = (
            f"AUTOMATED SAFETY ALERT!\n\n"
            f"User {user_email} set a 'Safe Arrival' timer but failed to check in.\n"
            f"This could indicate they are in trouble.\n\n"
            f"Last known location: {map_link}"
        )
        
        for contact in contacts:
            if contact['contact_email']:
                send_email_otp(contact['contact_email'], alert_body)
                
        send_email_otp("crystalcharm1230@gmail.com", f"TIMER EXPIRED: {alert_body}")
        
    return jsonify({"status": "alert_sent"})

# ---------------------- ADMIN & UPLOADS ----------------------
@app.route('/save_recording', methods=['POST'])
def save_recording():
    if "email" not in session: return jsonify({"status": "error", "message": "Unauthorized"}), 401
    if 'video_data' not in request.files: return jsonify({"status": "error", "message": "No data received"}), 400
    file = request.files['video_data']
    unique_filename = f"{uuid.uuid4()}.webm"
    file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT username FROM users WHERE email=?", (session['email'],))
    user_row = cur.fetchone()
    cur.execute("INSERT INTO recordings (username, email, file_name) VALUES (?, ?, ?)", (user_row['username'], session['email'], unique_filename))
    con.commit()
    con.close()
    return jsonify({"status": "success"})

@app.route('/admin')
def admin_panel():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row   # ✅ IMPORTANT FIX
    cur = con.cursor()

    cur.execute("SELECT * FROM recordings ORDER BY timestamp DESC")
    recs = cur.fetchall()

    cur.execute("SELECT * FROM emergency_contacts")
    all_contacts = cur.fetchall()

    con.close()
    return render_template(
        "admin.html",
        recordings=recs,
        contacts=all_contacts
    )


# ---------------------- CHATBOT ----------------------
@app.route('/aichats', methods=['GET', 'POST'])
def aichats_page():
    if "email" not in session:
        return redirect('/login')

    if request.method == 'POST':
        data = request.get_json()
        user_msg = data.get("message", "").lower()

        if "safety" in user_msg or "safe" in user_msg:
            reply = "Stay aware of your surroundings and share location with trusted people."
        elif "women" in user_msg:
            reply = "Trust your instincts and carry a charged phone."
        elif "emergency" in user_msg or "help" in user_msg:
            reply = "Call local emergency services immediately or reach out to trusted contacts."
        else:
            reply = "I'm your safety assistant. You can ask me about safety tips or emergency help."

        return jsonify({"reply": reply})

    return render_template("aichats.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == "__main__":
    app.run()
