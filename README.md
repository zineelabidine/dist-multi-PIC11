# 🧪 DistillSim - Simulateur de Distillation Multicomposants

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-2.3%2B-green.svg)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**DistillSim** est un simulateur web interactif de distillation mult icomposants développé pour l'enseignement du génie chimique. Il combine des méthodes de dimensionnement rapide (**Short-cut**: Fenske-Underwood-Gilliland-Kirkbride) et une simulation rigoureuse (**MESH** Bubble Point) avec analyse énergétique complète.

---

## ✨ Fonctionnalités

### 🎯 Simulations
- ✅ **Méthode Short-cut**: Calcul rapide de $N_{\min}$, $R_{\min}$, plateau d'alimentation
- ✅ **Solveur MESH rigoureux**: Profils de température, composition, débits par plateau
- ✅ **Analyse énergétique**: Calcul duties condenseur ($Q_c$) et rebouilleur ($Q_r$)
- ✅ **Détection plateau optimal**: Basé sur similarité de composition avec l'alimentation

### 📊 Visualisation Interactive
- 📈 **Graphiques Plotly**: Température, compositions (liquide/vapeur/empilé), débits
- 🎨 **Affichage dynamique**: Indication plateau d'alimentation sur tous les graphiques
- 📐 **Zoom/Pan**: Interaction complète avec les courbes

### 💾 Export Multi-Formats
- 📄 **CSV**: Tableaux de données brutes
- 📊 **Excel**: Classeur multi-feuilles (Résumé, Compositions, Profils MESH)
- 📑 **PDF**: Rapport complet avec **graphiques intégrés** (3 graphiques capturés automatiquement)

### 🛡️ Robustesse
- ✅ **Validation serveur**: Vérification exhaustive des entrées (ranges, types)
- 📝 **Logging**: Traçabilité complète des opérations (fichier `distillsim.log`)
- ⚠️ **Messages d'erreur**: Notifications claires en cas de problème

---

## 🚀 Installation

### Prérequis
- **Python 3.10+**
- **pip** (gestionnaire de paquets Python)

### Étapes

1. **Cloner le dépôt**:
   ```bash
   git clone <URL_REPO>
   cd distillation/dist-multi-PIC11
   ```

2. **Créer un environnement virtuel** (recommandé):
   ```bash
   python -m venv .venv
   
   # Activation (Windows)
   .venv\Scripts\activate
   
   # Activation (Linux/Mac)
   source .venv/bin/activate
   ```

3. **Installer les dépendances**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Lancer l'application**:
   ```bash
   cd distillsim
   python app.py
   ```

5. **Accéder au simulateur**:
   Ouvrir un navigateur à l'adresse:
   ```
   http://127.0.0.1:5000
   ```

---

## 📖 Guide d'Utilisation Rapide

### Exemple: Séparation Benzène-Toluène-o-Xylène

1. **Charger l'exemple BTX**: Cliquer sur "Charger Exemple BTX"
2. **Configurer les paramètres**:
   - Débit alimentation: `100 kmol/h`
   - État thermique $q$: `1` (liquide saturé)
   - Pression: `1 atm`
   - Récupérations: LK `0.95`, HK `0.95`
   - Reflux: $R/R_{\min} = 1.3$
   - ✅ Cocher "Simulation MESH"

3. **Lancer la simulation**: Cliquer sur "Lancer la Simulation"

4. **Résultats obtenus**:
   - **Short-cut**: $D = 43.9$ kmol/h, $R_{\min} = 0.263$, $N_{\text{théo}} = 4.7$
   - **MESH**: Profils de T/x/y, $Q_c = -629$ kW, $Q_r = 601$ kW
   - **Graphiques**: Visualisation interactive des profils

5. **Exporter**: Utiliser les boutons CSV/Excel/PDF pour sauvegarder les résultats

---

## 🏗️ Architecture

```
distillsim/
├── app.py                 # Backend Flask (routes, API)
├── models/
│   ├── compound.py        # Propriétés thermodynamiques
│   ├── thermodynamics.py  # VLE (Raoult's Law)
│   ├── shortcut_methods.py # Fenske, Underwood, Gilliland, Kirkbride
│   └── mesh_solver.py     # Solveur MESH rigoureux
├── static/
│   ├── css/style.css      # Styles personnalisés
│   └── js/
│       ├── app.js         # Logique simulation
│       └── export.js      # Fonctions export CSV/Excel/PDF
├── templates/
│   ├── base.html          # Template de base
│   ├── index.html         # Page d'accueil
│   ├── simulator.html     # Interface simulateur
│   ├── theory.html        # Théorie (équations)
│   └── about.html         # À propos
└── tests/
    └── benchmark_aspen.py # Validation vs Aspen Plus
```

---

## 🔬 Validation

Le simulateur a été validé par benchmark contre **Aspen Plus DSTWU** (méthode short-cut professionnelle):

| Paramètre | DistillSim | Aspen Plus | Écart |
|-----------|------------|------------|-------|
| $N_{\min}$ | 3.22 | 3.23 | **±0.3%** ✅ |
| $Q_c$ (kW) | -629 | -681 | **±7.6%** ✅ |
| $Q_r$ (kW) | 601 | 715 | **±16%** ⚠️ |

Les écarts sur les duties énergétiques et $R_{\min}$ sont dus aux **différences de modèles thermodynamiques**:
- **DistillSim**: Loi de Raoult (VLE idéal)
- **Aspen Plus**: Peng-Robinson (EOS rigoureux)

Pour un outil pédagogique, la précision est **excellente**.

---

## 🐛 Bugs Critiques Corrigés

### 1. **Hvap Mass vs Molar** (×12 error)
**Problème**: Utilisait `Hvap` (J/kg) au lieu de `Hvapm` (J/mol)  
**Impact**: Duties énergétiques surestimés de 1200%  
**Fix**: [`compound.py:73`](./distillsim/models/compound.py#L73)

### 2. **Conversion kmol → mol** (×1000 error)
**Problème**: Manquait facteur 1000 pour convertir débits molaires  
**Impact**: Duties divisés par 1000  
**Fix**: [`mesh_solver.py:216-220`](./distillsim/models/mesh_solver.py#L216-L220)

### 3. **Input Validation**
**Problème**: Reflux `1.3` refusé (HTML5 validation)  
**Fix**: `step="0.01"` au lieu de `0.1` dans [`simulator.html`](./distillsim/templates/simulator.html#L84)

---

## ⚠️ Limitations Connues

### Thermodynamique
- **Modèle**: Loi de Raoult uniquement (pas de coefficients d'activité)
- **Applicabilité**: Mélanges idéaux ou faiblement non-idéaux
- **Non supporté**: Azéotropes, systèmes polaires (alcool-eau)

### Solveur MESH
- **CMO**: Hypothèse Constant Molar Overflow (pas de bilan énergétique rigoureux par plateau)
- **Convergence**: Peut diverger pour systèmes très non-idéaux ou N > 50 plateaux

### Méthode Short-cut
- **Binaire équivalent**: Traite la séparation comme binaire (clés LK/HK)
- **Non-clés**: Distribution simplifiée

---

## 🔮 Perspectives de Développement

### Thermodynamique
- [ ] Implémenter **NRTL/UNIQUAC** (modèles d'activité)
- [ ] Ajouter **Peng-Robinson** ou **SRK** (équations d'état)
- [ ] Base de données paramètres binaires (VLE-Calc, DECHEMA)

### Solveur MESH
- [ ] Bilan énergétique rigoureux (abandon CMO)
- [ ] Méthode **Inside-Out** (convergence plus robuste)
- [ ] Support **flash adiabatique** pour plateau d'alimentation

### Interface
- [ ] Mode **batch** (upload fichier CSV avec N simulations)
- [ ] Comparaison **multi-scénarios** (variation paramètres)
- [ ] Export **animations** (évolution profils au cours des itérations)

### Optimisation
- [ ] Minimisation $Q_r$ sous contraintes (pureté, récupération)
- [ ] **Pinch analysis** (intégration thermique)

---

## 📚 Références

1. **McCabe, Smith, Harriott** (2005). *Unit Operations of Chemical Engineering*, 7th Ed.
2. **Treybal** (1980). *Mass Transfer Operations*, 3rd Ed.
3. **Seader, Henley, Roper** (2011). *Separation Process Principles*, 3rd Ed.
4. **Fenske** (1932). *Fractionation of Straight-Run Pennsylvania Gasoline*. Ind. Eng. Chem.
5. **Gilliland** (1940). *Multicomponent Rectification*. Ind. Eng. Chem.

---

## 👥 Crédits

- **Développement**: Projet de Modélisation et Simulation, UM5 Rabat
- **Encadrement**: Professeur BAKHER
- **Assistant IA**: Code review, debugging, documentation

---

## 📄 Licence

Ce projet est sous licence **MIT**. Voir [LICENSE](LICENSE) pour plus de détails.

---

## 🤝 Contribution

Les contributions sont les bienvenues! Pour proposer des améliorations:
1. Fork le projet
2. Créer une branche (`git checkout -b feature/amelioration`)
3. Commit les changements (`git commit -m 'Ajout fonctionnalité X'`)
4. Push vers la branche (`git push origin feature/amelioration`)
5. Ouvrir une Pull Request

---

## 📧 Contact

Pour toute question ou suggestion:
- 📧 Email: [oumarbarry75271687@gmail.com](mailto:oumarbarry75271687@gmail.com)
- 🎓 Institution: Facluté des Sciences et Techniques de Settat

---

**Bonne simulation! 🧪🔬**
