# DistillSim - Simulateur de Distillation Multicomposants

DistillSim est une application web moderne pour la simulation de colonnes de distillation, conçue pour les étudiants et ingénieurs en génie chimique. Elle combine des méthodes simplifiées (Fenske-Underwood-Gilliland) et une résolution rigoureuse MESH.

## 🚀 Fonctionnalités

- **Base de Données Complète** : Accès à plus de 13,000 composés via la bibliothèque `thermo`.
- **Méthodes Courtes** : Calcul rapide du nombre de plateaux, reflux minimum et position d'alimentation.
- **Solver MESH Rigoureux** : Résolution des profils de température et composition plateau par plateau (Méthode Bubble Point).
- **Interface Moderne** : UI responsive, graphiques interactifs Plotly, et design intuitif.
- **Export** : Résultats détaillés et visualisations professionnelles.

## 🛠️ Installation

1.  **Pré-requis** : Python 3.8+
2.  **Cloner le projet** ou télécharger les fichiers.
3.  **Installer les dépendances** :
    ```bash
    pip install -r requirements.txt
    ```

## ▶️ Lancement

Exécutez l'application Flask :

```bash
python app.py
```

Ouvrez votre navigateur à l'adresse : `http://127.0.0.1:5000`

## 📂 Structure du Projet

```text
distillsim/
├── app.py                  # Application Flask
├── models/                 # Modèles de calcul
│   ├── compound.py         # Gestion des composés
│   ├── thermodynamics.py   # Calculs VLE (Raoult)
│   ├── shortcut_methods.py # Fenske, Underwood, etc.
│   └── mesh_solver.py      # Solver MESH (Wang-Henke/BP)
├── static/                 # Assets (CSS, JS)
├── templates/              # Pages HTML
└── requirements.txt        # Dépendances
```

## ⚠️ Notes Techniques

- Le modèle thermodynamique actuel est basé sur la **Loi de Raoult** (Phase liquide idéale, Phase vapeur idéale). Il est adapté pour les mélanges d'hydrocarbures idéaux (ex: BTX, Alcanes).
- Pour les mélanges non-idéaux (ex: Éthanol-Eau), les résultats seront approximatifs.

## 👥 Auteurs

Projet réalisé dans le cadre du cours de Modélisation et Simulation des Procédés.
