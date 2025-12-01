from flask import Flask, render_template, request, url_for
from exemple_btx import run_btx_simulation

app = Flask(__name__)

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        # On lance la simulation avec les paramètres par défaut
        results = run_btx_simulation()

        # Noms des images (si tu les enregistres dans static/)
        images = {
            "bilan": url_for('static', filename='btx_bilan_matiere.png'),
            "shortcut": url_for('static', filename='btx_shortcut_results.png'),
            "compo": url_for('static', filename='btx_composition_profiles.png'),
            "temp": url_for('static', filename='btx_temperature_profile.png'),
        }

        return render_template("results.html", results=results, images=images)

    # En GET : on affiche juste un bouton
    return render_template("index.html")


if __name__ == "__main__":
    print(">>> Démarrage de Flask...")
    app.run(debug=True)
