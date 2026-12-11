import sqlite3, hashlib, os
import streamlit as st

DB = "unilink_v3.db"
FREE = ("gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "icloud.com")
MAXB = 2_000_000
OTHERS = "Others (not in this list - type it below)"
PK_CITIES = ["Islamabad", "Rawalpindi", "Lahore", "Karachi", "Faisalabad", "Multan", "Peshawar", "Quetta", "Hyderabad",
             "Sialkot", "Gujranwala", "Gujrat", "Sargodha", "Bahawalpur", "Sukkur", "Jamshoro", "Abbottabad", "Mardan",
             "Swat", "Taxila", "Muzaffarabad", "Mirpur", "Gilgit", "Other city in Pakistan"]
PK_UNIS = [
    ("NUST", "Islamabad"), ("COMSATS", "Islamabad"), ("LUMS", "Lahore"),
    ("Quaid-i-Azam University", "Islamabad"), ("PIEAS", "Islamabad"), ("International Islamic University Islamabad", "Islamabad"),
    ("Air University", "Islamabad"), ("Capital University of Science and Technology (CUST)", "Islamabad"),
    ("Bahria University", "Islamabad"), ("FAST-NUCES", "Islamabad"), ("Institute of Space Technology (IST)", "Islamabad"),
    ("Riphah International University", "Islamabad"), ("National Defence University (NDU)", "Islamabad"),
    ("Allama Iqbal Open University", "Islamabad"), ("Fatima Jinnah Women University", "Rawalpindi"),
    ("PMAS Arid Agriculture University", "Rawalpindi"), ("UET Lahore", "Lahore"), ("University of the Punjab", "Lahore"),
    ("University of Lahore", "Lahore"), ("Government College University Lahore", "Lahore"),
    ("Lahore College for Women University", "Lahore"), ("University of Management and Technology (UMT)", "Lahore"),
    ("Information Technology University (ITU)", "Lahore"), ("University of Veterinary and Animal Sciences", "Lahore"),
    ("Forman Christian College University", "Lahore"), ("Beaconhouse National University", "Lahore"),
    ("University of Education", "Lahore"), ("Virtual University of Pakistan", "Lahore"), ("Superior University", "Lahore"),
    ("UET Taxila", "Taxila"), ("University of Gujrat", "Gujrat"), ("University of Sargodha", "Sargodha"),
    ("University of Agriculture Faisalabad", "Faisalabad"), ("Government College University Faisalabad", "Faisalabad"),
    ("National Textile University", "Faisalabad"), ("Bahauddin Zakariya University", "Multan"),
    ("Islamia University of Bahawalpur", "Bahawalpur"), ("GIK Institute (GIKI)", "Swabi"),
    ("University of Peshawar", "Peshawar"), ("UET Peshawar", "Peshawar"), ("Islamia College University Peshawar", "Peshawar"),
    ("Khyber Medical University", "Peshawar"), ("Abdul Wali Khan University Mardan", "Mardan"), ("University of Swat", "Swat"),
    ("Habib University", "Karachi"), ("NED University of Engineering and Technology", "Karachi"),
    ("University of Karachi", "Karachi"), ("Aga Khan University", "Karachi"), ("IBA Karachi", "Karachi"),
    ("Dow University of Health Sciences", "Karachi"), ("Iqra University", "Karachi"), ("Hamdard University", "Karachi"),
    ("Sir Syed University of Engineering and Technology", "Karachi"), ("Mehran UET", "Jamshoro"),
    ("University of Sindh", "Jamshoro"), ("QUEST Nawabshah", "Nawabshah"), ("Sukkur IBA University", "Sukkur"),
    ("Shah Abdul Latif University", "Khairpur"), ("University of Balochistan", "Quetta"), ("BUITEMS", "Quetta"),
    ("University of Azad Jammu and Kashmir", "Muzaffarabad"), ("Mirpur University of Science and Technology", "Mirpur"),
    ("Karakoram International University", "Gilgit"),
]


def read(sql, p=()):
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    rows = [dict(r) for r in c.execute(sql, p).fetchall()]
    c.close(); return rows


def one(sql, p=()):
    r = read(sql, p); return r[0] if r else None


def run(sql, p=()):
    c = sqlite3.connect(DB); cur = c.execute(sql, p); c.commit(); i = cur.lastrowid; c.close(); return i


def hp(pw, salt): return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 100000).hex()


def add_user(email, pw, role, name, status, position="", org="", proof_name="", proof=None):
    salt = os.urandom(16).hex()
    return run("INSERT INTO users(email,salt,pw,role,name,status,position,org,proof_name,proof) VALUES (?,?,?,?,?,?,?,?,?,?)",
               (email.lower(), salt, hp(pw, salt), role, name, status, position, org, proof_name, proof))


NEED = {"users": "proof", "universities": "dean_id", "students": "photo", "projects": "user_id",
        "certs": "data", "requests": "user_id", "invites": "student_id"}


def reset_if_old():
    """If the database file has an old table layout, wipe it so it can be rebuilt."""
    for t, col in NEED.items():
        cols = [r["name"] for r in read(f"PRAGMA table_info({t})")]
        if cols and col not in cols:
            c = sqlite3.connect(DB)
            for x in NEED: c.execute(f"DROP TABLE IF EXISTS {x}")
            c.commit(); c.close(); return


def merge_duplicates():
    """Merge universities that share the same name (ignoring capitals) into one."""
    seen = {}
    for u in read("SELECT * FROM universities ORDER BY id"):
        k = (u["name"] or "").strip().lower()
        if k not in seen:
            seen[k] = u; continue
        keep = seen[k]
        run("UPDATE students SET uni_id=? WHERE uni_id=?", (keep["id"], u["id"]))
        if u["verified"] and not keep["verified"]:
            run("UPDATE universities SET verified=1 WHERE id=?", (keep["id"],)); keep["verified"] = 1
        if u["dean_id"]:
            if keep["dean_id"] is None:
                run("UPDATE universities SET dean_id=? WHERE id=?", (u["dean_id"], keep["id"])); keep["dean_id"] = u["dean_id"]
            else:
                run("UPDATE users SET status='removed' WHERE id=?", (u["dean_id"],))
        run("DELETE FROM universities WHERE id=?", (u["id"],))


def setup():
    reset_if_old()
    c = sqlite3.connect(DB)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE, salt TEXT, pw TEXT,
        role TEXT, name TEXT, status TEXT, position TEXT, org TEXT, proof_name TEXT, proof BLOB);
    CREATE TABLE IF NOT EXISTS universities(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, city TEXT, dean_id INTEGER, verified INTEGER);
    CREATE TABLE IF NOT EXISTS students(user_id INTEGER PRIMARY KEY, uni_id INTEGER, dept TEXT, bio TEXT, skills TEXT, github TEXT, photo BLOB);
    CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT, url TEXT, about TEXT);
    CREATE TABLE IF NOT EXISTS certs(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT, fname TEXT, data BLOB);
    CREATE TABLE IF NOT EXISTS requests(id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, title TEXT, about TEXT, skills TEXT, budget INTEGER, deadline TEXT);
    CREATE TABLE IF NOT EXISTS invites(id INTEGER PRIMARY KEY AUTOINCREMENT, request_id INTEGER, student_id INTEGER);
    """)
    c.commit(); n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]; c.close()
    merge_duplicates()


def score(needed, offered):
    a = {s.strip().lower() for s in needed.split(",") if s.strip()}
    b = {s.strip().lower() for s in offered.split(",") if s.strip()}
    return round(100 * len(a & b) / len(a)) if a else 0


def show(rows, cols):
    if not rows:
        st.info("Nothing here yet."); return
    t = ["| " + " | ".join(c.replace("_", " ").title() for c in cols) + " |", "|" + "---|" * len(cols)]
    t += ["| " + " | ".join(str(r[c]).replace("|", "/") for c in cols) + " |" for r in rows]
    st.markdown("\n".join(t))


def get_file(label, types, key):
    f = st.file_uploader(label, type=types, key=key)
    if f and f.size > MAXB:
        st.warning("File too large (max 2 MB)."); return None
    return f


def profile(sid, ctx):
    s = one("SELECT s.*, u.name, un.name AS uni FROM students s JOIN users u ON u.id=s.user_id JOIN universities un ON un.id=s.uni_id WHERE s.user_id=?", (sid,))
    a, b = st.columns([1, 3])
    if s["photo"]: a.image(s["photo"], width=110)
    else: a.markdown("## 👤")
    b.markdown(f"**{s['name']}** | {s['uni']} | {s['dept']}")
    b.write(s["bio"]); b.write("Skills: " + str(s["skills"]))
    if s["github"]: b.markdown(f"GitHub: [{s['github']}]({s['github']})")
    for p in read("SELECT * FROM projects WHERE user_id=?", (sid,)):
        st.markdown(f"- **{p['title']}**: [{p['url']}]({p['url']}) {p['about']}")
    for c in read("SELECT * FROM certs WHERE user_id=?", (sid,)):
        st.download_button(f"📄 {c['title']}", c["data"], file_name=c["fname"], key=f"c{c['id']}{ctx}")


DEMO = ("dean@nust.edu.pk", "ali@student.edu.pk", "sara@student.edu.pk", "usman@student.edu.pk", "hr@technova.com", "admin@unilink.pk")


def secret(k):
    try:
        v = st.secrets[k]
        return str(v).strip() if v else None
    except Exception:
        return None


@st.cache_resource
def init_admin():
    """Runs once when the app starts: removes old demo accounts, creates the ONE admin from Streamlit Secrets."""
    ae, ap = secret("ADMIN_EMAIL"), secret("ADMIN_PASSWORD")
    ae = ae.lower() if ae else None
    for e in DEMO:
        if e == ae: continue
        for u in read("SELECT id FROM users WHERE email=?", (e,)):
            i = u["id"]
            run("DELETE FROM invites WHERE student_id=? OR request_id IN (SELECT id FROM requests WHERE user_id=?)", (i, i))
            for t in ("students", "projects", "certs", "requests"): run(f"DELETE FROM {t} WHERE user_id=?", (i,))
            run("DELETE FROM users WHERE id=?", (i,))
    run("UPDATE universities SET dean_id=NULL WHERE dean_id IS NOT NULL AND dean_id NOT IN (SELECT id FROM users)")
    run("DELETE FROM universities WHERE name IN ('NUST','COMSATS','LUMS') AND dean_id IS NULL AND id NOT IN (SELECT uni_id FROM students)")
    if ae and ap:
        run("DELETE FROM users WHERE role='admin' AND email<>?", (ae,))
        if one("SELECT id FROM users WHERE email=?", (ae,)):
            salt = os.urandom(16).hex()
            run("UPDATE users SET role='admin', status='approved', salt=?, pw=? WHERE email=?", (salt, hp(ap, salt), ae))
        else:
            add_user(ae, ap, "admin", "Platform Admin", "approved")
    return True


setup()
init_admin()
st.set_page_config(page_title="UniLink", page_icon="🎓", layout="wide")
U = st.session_state.get("user")
if U and not one("SELECT id FROM users WHERE id=? AND status='approved'", (U["id"],)):
    st.session_state["user"] = U = None
role = U["role"] if U else None
menus = {None: ["Home", "Universities", "Login", "Register"],
         "admin": ["Approvals", "Account"], "dean": ["Student approvals", "My students", "Account"],
         "student": ["My portfolio", "Universities", "Account"],
         "industry": ["Post a request", "Find students", "My requests", "Account"]}
st.sidebar.title("🎓 UniLink")
if U:
    st.sidebar.write(f"Logged in: **{U['name']}** ({role})")
    if st.sidebar.button("Log out"):
        st.session_state["user"] = None; st.rerun()
page = st.sidebar.radio("Go to", menus[role])

if page == "Home":
    st.title("UniLink")
    st.write("Industries post projects. Verified university students, professors and PhD scholars carry them out, "
             "with portfolios as proof of their work.")
    st.write("Use **Register** in the menu to join as a student, a dean or an industry representative. Deans and industries are verified by the platform admin before they can log in.")

elif page == "Universities":
    st.title("Verified universities")
    rows = read("SELECT un.name, un.city, (SELECT COUNT(*) FROM students s JOIN users u ON u.id=s.user_id WHERE s.uni_id=un.id AND u.status='approved') AS students FROM universities un WHERE un.verified=1")
    show(rows, ["name", "city", "students"])

elif page == "Login":
    st.title("Login")
    if not one("SELECT id FROM users WHERE role='admin'"):
        st.warning("The platform admin account is not set up yet. The owner must add ADMIN_EMAIL and ADMIN_PASSWORD in Streamlit Secrets.")
    with st.form("login"):
        em = st.text_input("Email"); pw = st.text_input("Password", type="password")
        if st.form_submit_button("Login"):
            u = one("SELECT * FROM users WHERE email=?", (em.lower().strip(),))
            if not u or hp(pw, u["salt"]) != u["pw"]: st.error("Wrong email or password.")
            elif u["status"] != "approved": st.warning(f"Your account is {u['status']}." + (" Please wait for approval." if u["status"] == "pending" else " Please contact the platform admin."))
            else:
                st.session_state["user"] = {"id": u["id"], "name": u["name"], "role": u["role"]}; st.rerun()

elif page == "Register":
    st.title("Register")
    kind = st.radio("I am a", ["Student", "Dean", "Industry (CEO / HR / Head of Dept.)"], horizontal=True)
    with st.form("reg", clear_on_submit=False):
        name = st.text_input("Full name"); em = st.text_input("Email").lower().strip(); pw = st.text_input("Password", type="password")
        if kind == "Student":
            unis = read("SELECT id, name FROM universities WHERE verified=1")
            un = st.selectbox("University", [u["name"] for u in unis]); dept = st.text_input("Department")
            st.caption("Your dean must approve your account.")
        elif kind == "Dean":
            taken = {r["name"].lower() for r in read("SELECT name FROM universities WHERE dean_id IS NOT NULL")}
            cities = dict(PK_UNIS)
            for r in read("SELECT name, city FROM universities WHERE dean_id IS NULL"): cities.setdefault(r["name"], r["city"])
            options = sorted(n for n in cities if n.lower() not in taken)
            pick = st.selectbox("Your university in Pakistan (type to search; universities that already have a dean are hidden)", [OTHERS] + options)
            newn = st.text_input("If you chose Others: type the full university name"); city = st.selectbox("City (for Others)", PK_CITIES)
            st.caption("Only universities located in Pakistan are accepted. Use your official email ending in .edu.pk or .ac.pk.")
            proof = get_file("Upload ID card or appointment letter", ["pdf", "png", "jpg"], "p1")
        else:
            org = st.text_input("Company name"); pos = st.selectbox("Your position", ["CEO", "HR Manager", "Head of Department"])
            st.caption("Use your company email (not Gmail/Yahoo).")
            proof = get_file("Upload company proof (visiting card, registration, letter)", ["pdf", "png", "jpg"], "p2")
        if st.form_submit_button("Submit"):
            if not (name and em and pw) or one("SELECT id FROM users WHERE email=?", (em,)):
                st.error("Fill all fields with a new email.")
            elif len(pw) < 8:
                st.error("Password must be at least 8 characters.")
            elif kind == "Student":
                uid = add_user(em, pw, "student", name, "pending")
                run("INSERT INTO students(user_id,uni_id,dept,skills) VALUES (?,?,?,'')", (uid, [u["id"] for u in unis if u["name"] == un][0], dept))
                st.success("Registered! Wait for your dean to approve you.")
            elif kind == "Dean":
                newn = newn.strip()
                known = {n.lower() for n, _ in PK_UNIS}
                if not em.endswith((".edu.pk", ".ac.pk")) or not proof:
                    st.error("A Pakistani university email (.edu.pk or .ac.pk) and a proof document are required.")
                elif pick == OTHERS:
                    if not newn: st.error("Type the university name, or choose it from the list.")
                    elif newn.lower() in known or one("SELECT id FROM universities WHERE lower(name)=?", (newn.lower(),)):
                        st.error("This university is already on UniLink. Choose it from the list, or ask the admin if its dean has changed.")
                    else:
                        uid = add_user(em, pw, "dean", name, "pending", "Dean", newn, proof.name, proof.getvalue())
                        run("INSERT INTO universities(name,city,dean_id,verified) VALUES (?,?,?,0)", (newn, city, uid))
                        st.success("Submitted! The admin will check that it is a university in Pakistan and verify you.")
                else:
                    row = one("SELECT id, dean_id FROM universities WHERE lower(name)=?", (pick.lower(),))
                    if row and row["dean_id"]: st.error("This university already has a dean.")
                    else:
                        uid = add_user(em, pw, "dean", name, "pending", "Dean", pick, proof.name, proof.getvalue())
                        if row: run("UPDATE universities SET dean_id=? WHERE id=?", (uid, row["id"]))
                        else: run("INSERT INTO universities(name,city,dean_id,verified) VALUES (?,?,?,0)", (pick, cities.get(pick, ""), uid))
                        st.success("Submitted! The platform admin will verify you.")
            else:
                if em.split("@")[-1] in FREE or not proof or not org: st.error("Company email (not Gmail/Yahoo), company name and proof are required.")
                else:
                    add_user(em, pw, "industry", name, "pending", pos, org, proof.name, proof.getvalue())
                    st.success("Submitted! The platform admin will verify you.")

elif page == "Approvals":
    st.title("Pending deans and industries")
    pend = read("SELECT * FROM users WHERE status='pending' AND role IN ('dean','industry')")
    if not pend: st.info("No pending requests.")
    for u in pend:
        x = one("SELECT name, city FROM universities WHERE dean_id=?", (u["id"],)) if u["role"] == "dean" else None
        where = f" | {x['name']}, {x['city']}" if x else ""
        st.markdown(f"**{u['name']}** | {u['role']} | {u['position']} | {u['org']}{where} | {u['email']}")
        if u["proof"]: st.download_button("View proof document", u["proof"], file_name=u["proof_name"], key=f"pf{u['id']}")
        a, b = st.columns(2)
        if a.button("Approve", key=f"a{u['id']}"):
            run("UPDATE users SET status='approved' WHERE id=?", (u["id"],))
            run("UPDATE universities SET verified=1 WHERE dean_id=?", (u["id"],)); st.rerun()
        if b.button("Reject", key=f"r{u['id']}"):
            run("UPDATE users SET status='rejected' WHERE id=?", (u["id"],))
            run("UPDATE universities SET dean_id=NULL WHERE dean_id=?", (u["id"],))
            run("DELETE FROM universities WHERE dean_id IS NULL AND verified=0"); st.rerun()
    st.subheader("Change a university's dean")
    deans = read("SELECT un.name, u.name AS dean, u.id AS uid FROM universities un JOIN users u ON u.id=un.dean_id WHERE u.status='approved'")
    if not deans: st.info("No universities with a dean yet.")
    else:
        pickd = st.selectbox("University", [f"{d['name']} (dean: {d['dean']})" for d in deans], key="rmdean")
        if st.button("Remove current dean", key="rmbtn"):
            d = deans[[f"{x['name']} (dean: {x['dean']})" for x in deans].index(pickd)]
            run("UPDATE users SET status='removed' WHERE id=?", (d["uid"],))
            run("UPDATE universities SET dean_id=NULL WHERE dean_id=?", (d["uid"],))
            st.success("Dean removed. A new dean can now register for this university."); st.rerun()

elif page == "Student approvals":
    st.title("Approve your students")
    uni = one("SELECT * FROM universities WHERE dean_id=?", (U["id"],))
    if not uni: st.info("No university is linked to your account."); st.stop()
    pend = read("SELECT u.id, u.name, u.email, s.dept FROM users u JOIN students s ON s.user_id=u.id WHERE u.status='pending' AND s.uni_id=?", (uni["id"],))
    if not pend: st.info("No pending students.")
    for s in pend:
        st.write(f"**{s['name']}** | {s['email']} | {s['dept']}")
        a, b = st.columns(2)
        if a.button("Approve", key=f"sa{s['id']}"): run("UPDATE users SET status='approved' WHERE id=?", (s["id"],)); st.rerun()
        if b.button("Reject", key=f"sr{s['id']}"): run("UPDATE users SET status='rejected' WHERE id=?", (s["id"],)); st.rerun()

elif page == "My students":
    uni = one("SELECT * FROM universities WHERE dean_id=?", (U["id"],))
    if not uni: st.info("No university is linked to your account."); st.stop()
    st.title(f"Students of {uni['name']}")
    show(read("SELECT u.name, u.email, s.dept, s.skills FROM users u JOIN students s ON s.user_id=u.id WHERE u.status='approved' AND s.uni_id=?", (uni["id"],)), ["name", "email", "dept", "skills"])

elif page == "My portfolio":
    st.title("My portfolio")
    s = one("SELECT * FROM students WHERE user_id=?", (U["id"],))
    with st.form("pf"):
        photo = get_file("Profile photo", ["png", "jpg", "jpeg"], "ph")
        dept = st.text_input("Department", s["dept"] or ""); bio = st.text_area("About me", s["bio"] or "")
        skills = st.text_input("Skills (comma separated)", s["skills"] or ""); gh = st.text_input("GitHub link", s["github"] or "")
        if st.form_submit_button("Save profile"):
            run("UPDATE students SET dept=?, bio=?, skills=?, github=? WHERE user_id=?", (dept, bio, skills, gh, U["id"]))
            if photo: run("UPDATE students SET photo=? WHERE user_id=?", (photo.getvalue(), U["id"]))
            st.success("Saved!"); st.rerun()
    with st.form("pj", clear_on_submit=True):
        st.subheader("Add a project link")
        t = st.text_input("Project title"); url = st.text_input("Link (GitHub, Drive...)"); ab = st.text_input("Short description")
        if st.form_submit_button("Add project") and t and url:
            run("INSERT INTO projects(user_id,title,url,about) VALUES (?,?,?,?)", (U["id"], t, url, ab)); st.rerun()
    with st.form("ct", clear_on_submit=True):
        st.subheader("Add a certificate")
        t = st.text_input("Certificate title"); f = get_file("File (PDF/photo)", ["pdf", "png", "jpg"], "ce")
        if st.form_submit_button("Add certificate") and t and f:
            run("INSERT INTO certs(user_id,title,fname,data) VALUES (?,?,?,?)", (U["id"], t, f.name, f.getvalue())); st.rerun()
    st.subheader("How industries see you"); profile(U["id"], "me")

elif page == "Post a request":
    st.title("Post a project or research request")
    with st.form("rq", clear_on_submit=True):
        t = st.text_input("Title"); ab = st.text_area("Description"); sk = st.text_input("Skills needed (comma separated)")
        bd = st.number_input("Budget (PKR)", min_value=0, step=5000); dl = st.date_input("Deadline")
        if st.form_submit_button("Post") and t and sk:
            run("INSERT INTO requests(user_id,title,about,skills,budget,deadline) VALUES (?,?,?,?,?,?)", (U["id"], t, ab, sk, int(bd), str(dl))); st.success("Posted!")

elif page == "Find students":
    st.title("Find students")
    reqs = read("SELECT * FROM requests WHERE user_id=?", (U["id"],))
    if not reqs: st.info("Post a request first, then you can rank and invite students.")
    else:
        titles = [x["title"] for x in reqs]
        chosen = st.selectbox("For which request?", titles)
        r = [x for x in reqs if x["title"] == chosen][0]
        studs = read("SELECT s.user_id, s.skills, u.name, un.name AS uni FROM students s JOIN users u ON u.id=s.user_id JOIN universities un ON un.id=s.uni_id WHERE u.status='approved'")
        for s in studs: s["m"] = score(r["skills"], s["skills"] or "")
        studs.sort(key=lambda s: s["m"], reverse=True)
        for s in studs:
            with st.expander(f"{s['name']} ({s['uni']}) | match {s['m']}%"):
                profile(s["user_id"], "f")
                if st.button("Invite to this project", key=f"inv{s['user_id']}"):
                    run("INSERT INTO invites(request_id, student_id) VALUES (?,?)", (r["id"], s["user_id"])); st.success("Invited!")

elif page == "My requests":
    st.title("My requests")
    for r in read("SELECT * FROM requests WHERE user_id=?", (U["id"],)):
        st.subheader(r["title"]); st.write(f"Budget PKR {r['budget']:,} | Deadline {r['deadline']} | Skills: {r['skills']}")
        show(read("SELECT u.name AS invited_student, u.email FROM invites i JOIN users u ON u.id=i.student_id WHERE i.request_id=?", (r["id"],)), ["invited_student", "email"])

elif page == "Account":
    st.title("Account")
    st.write(f"Logged in as **{U['name']}** ({role})")
    with st.form("pwd", clear_on_submit=True):
        old = st.text_input("Current password", type="password")
        new = st.text_input("New password (at least 8 characters)", type="password")
        new2 = st.text_input("Repeat new password", type="password")
        if st.form_submit_button("Change password"):
            row = one("SELECT salt, pw FROM users WHERE id=?", (U["id"],))
            if hp(old, row["salt"]) != row["pw"]: st.error("Current password is wrong.")
            elif len(new) < 8: st.error("New password must be at least 8 characters.")
            elif new != new2: st.error("The two new passwords do not match.")
            else:
                salt = os.urandom(16).hex()
                run("UPDATE users SET salt=?, pw=? WHERE id=?", (salt, hp(new, salt), U["id"]))
                st.success("Password changed.")
