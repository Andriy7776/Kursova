
from flask import Flask, render_template, request, redirect, session
import sqlite3, hashlib
from transformers import pipeline
from functools import lru_cache

app = Flask(__name__)
app.secret_key = "secret123"
DB = "reviews.db"

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, user TEXT, text TEXT, sentiment TEXT, score REAL, explanation TEXT)")
    conn.commit()
    conn.close()

@lru_cache(maxsize=1)
def get_model():
    return pipeline("sentiment-analysis", model="blanchefort/rubert-base-cased-sentiment")


def analyze(text):
    toxic_words = ["дурень","ідіот","тупий"]
    for word in toxic_words:
        if word in text.lower():
            return "blocked", 0, "Відгук містить образливі слова"

    model = get_model()
    result = model(text)[0]
    label = result['label']
    score = result['score']

    explanation = "Нейтральний відгук"

    if label == "POSITIVE" and score > 0.6:
        explanation = "Виявлено позитивні слова та емоції"
        return "positive", score, explanation

    elif label == "NEGATIVE" and score > 0.6:
        explanation = "Виявлено негативні слова та критику"
        return "negative", score, explanation

    return "neutral", score, explanation


@app.route("/", methods=["GET","POST"])
def index():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    if request.method == "POST":
        if "user" not in session:
            return redirect("/register")
        text = request.form["text"]
        sentiment, score, explanation = analyze(text)

        if sentiment == "blocked":
            return "Відгук заблоковано через токсичний текст"

        c.execute("INSERT INTO reviews (user,text,sentiment,score,explanation) VALUES (?,?,?,?,?)",
                  (session["user"], text, sentiment, score, explanation))
        conn.commit()
        return redirect("/")

    c.execute("SELECT user,text,sentiment,score,explanation FROM reviews ORDER BY id DESC")
    reviews = c.fetchall()

    total = len(reviews)
    pos = len([r for r in reviews if r[2]=="positive"])
    neg = len([r for r in reviews if r[2]=="negative"])
    neu = len([r for r in reviews if r[2]=="neutral"])
    rating = round((pos/total)*5,2) if total else 0

    conn.close()
    return render_template("index.html", reviews=reviews, rating=rating, user=session.get("user"), total=total, pos=pos, neg=neg, neu=neu)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        u = request.form["username"]
        p = hash_password(request.form["password"])
        conn = sqlite3.connect(DB)
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username,password) VALUES (?,?)",(u,p))
            conn.commit()
        except:
            pass
        conn.close()
        session["user"]=u
        return redirect("/")
    return render_template("register.html")


@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form["username"]
        p = hash_password(request.form["password"])
        conn = sqlite3.connect(DB)
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (u,p))
        user = c.fetchone()
        conn.close()
        if user:
            session["user"] = u
            return redirect("/")
        else:
            return "Невірний логін або пароль"
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
