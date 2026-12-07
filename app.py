from flask import Flask, render_template
app = Flask(__name__, template_folder="app/templates", static_folder="app/static")


@app.route("/")
@app.route("/home")
@app.route("/homepage")

def home():
    return render_template("homepage.html")

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/login")
def login():
    return render_template("login-page.html")

@app.route("/signup")
def signup():
    return render_template("signup.html")

@app.route("/forgot-password")
def forgot_password():
    return render_template("forgot.html")

@app.route("/mfa")
def mfa():
    return render_template("mfa.html")

@app.route("/reset-code")
def reset_code():
    return render_template("reset-code.html")

@app.route("/reset-password")
def reset_password():
    return render_template("reset-password.html")

# Information pages
@app.route("/privacy-policy")
def privacy():
    return render_template("privacy-policy.html")

@app.route("/terms-of-use")
def terms():
    return render_template("terms-of-use.html")


@app.route("/profile")
@app.route("/index")
def profile():
    return render_template("profilemanagement.html")

@app.route("/admin")
def admin():
    return render_template("adminmanagement.html")

@app.route("/map")
def facility_map():
    return render_template("map.html")

@app.route("/emergencyfinder")
def emergency_finder():
    return render_template("emergencyfinder.html")

@app.route("/emergency-contact")
def emergency_contact():
    return render_template("emergency-contact.html")

if __name__ == "__main__":
    app.run(debug=True)