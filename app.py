from flask import Flask, render_template
from exemple_btx import exemple_btx_complet

app = Flask(__name__)

@app.route("/")
def index():
    # Exécute ton code BTX
    results, thermo, visualizer = exemple_btx_complet()
    return render_template("resultats.html", results=results)

if __name__ == "__main__":
    app.run(debug=True)
