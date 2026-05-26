from flask import Flask, render_template, request, jsonify, send_file, session
from assistant import extract_text, generate_questions, build_pdf
import os, io, uuid

app = Flask(__name__)
app.secret_key = os.urandom(24)
store = {}

def sid(): return session.get("sid")
def data(): return store.get(sid(), {})

@app.route("/")
def index():
    s = str(uuid.uuid4())
    session["sid"] = s
    store[s] = {}
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload():
    jd, res = request.files.get("jd"), request.files.get("resume")
    if not jd or not res:
        return jsonify({"error": "Both files required"}), 400
    store[sid()] = {
        "jd_text": extract_text(jd, jd.filename),
        "resume_text": extract_text(res, res.filename),
        "jd_name": jd.filename, "resume_name": res.filename,
    }
    return jsonify({"status": "ok"})

@app.route("/start", methods=["POST"])
def start():
    d, body = data(), request.get_json()
    if not d.get("jd_text"):
        return jsonify({"error": "Upload documents first"}), 400
    try:
        qs = generate_questions(d["jd_text"], d["resume_text"],
                                body.get("manual_questions", []),
                                body.get("difficulty", "medium"))
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    d.update({"questions": qs, "transcript": [], "difficulty": body.get("difficulty", "medium")})
    return jsonify({"questions": qs})

@app.route("/answer", methods=["POST"])
def answer():
    d, body = data(), request.get_json()
    qs, tr = d.get("questions", []), d.get("transcript", [])
    i = body.get("q_index", 0)
    tr += [{"role": "interviewer", "text": qs[i] if i < len(qs) else "", "q_num": i + 1},
           {"role": "candidate", "text": body.get("answer", "")}]
    d["transcript"] = tr
    ni = i + 1
    return jsonify({"next_index": ni, "done": ni >= len(qs)})

@app.route("/download", methods=["POST"])
def download():
    d, body = data(), request.get_json()
    tr = list(d.get("transcript", []))
    if body.get("pending_question"):
        tr.append({"role": "interviewer", "text": body["pending_question"],
                   "q_num": body.get("pending_index", 0) + 1, "note": "(not answered)"})
    pdf = build_pdf(tr, d.get("jd_name",""), d.get("resume_name",""), d.get("difficulty","medium"))
    return send_file(io.BytesIO(bytes(pdf)), mimetype="application/pdf",
                     as_attachment=True, download_name="interview_transcript.pdf")

if __name__ == "__main__":
    app.run(debug=True)