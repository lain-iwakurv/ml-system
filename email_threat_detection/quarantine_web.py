from flask import Flask, render_template_string, send_file, redirect
from pathlib import Path
import subprocess

STORE = Path("/var/lib/quarantine/store")

app = Flask(__name__)

HTML = """
<h2>Quarantine Mail Viewer</h2>

<table border="1" cellpadding="5">
<tr>
<th>File</th>
<th>Action</th>
</tr>

{% for f in files %}
<tr>
<td>{{f}}</td>

<td>
<a href="/view/{{f}}">view</a> |
<a href="/release/{{f}}">release</a>
</td>

</tr>
{% endfor %}

</table>
"""
@app.route("/")
def index():

    if not STORE.exists():
        return "Quarantine directory not found"

    files = sorted([p.name for p in STORE.glob("*.eml")])

    return render_template_string(HTML, files=files)


@app.route("/view/<name>")
def view(name):

    path = STORE / name

    return send_file(path)


@app.route("/release/<name>")
def release(name):

    path = STORE / name

    subprocess.run([
        "sudo",
        "-u",
        "quarantine",
        "/usr/local/bin/release_mail.py",
        str(path),
        "--to",
        "madi@localhost"
    ])

    return redirect("/")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8080, debug=True)
