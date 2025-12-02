// Gestion de la composition dynamique
document.addEventListener('DOMContentLoaded', function() {
    updateCompositionInputs();
    
    // Écouteurs pour les cases à cocher des composés
    document.querySelectorAll('.compound-check').forEach(checkbox => {
        checkbox.addEventListener('change', updateCompositionInputs);
    });
});

function updateCompositionInputs() {
    const container = document.getElementById('composition-inputs');
    const selectedCompounds = Array.from(document.querySelectorAll('.compound-check:checked'))
        .map(cb => cb.value);
    
    container.innerHTML = '';
    
    selectedCompounds.forEach((compound, index) => {
        const div = document.createElement('div');
        div.className = 'col-md-4 compound-input-group';
        
        const label = getCompoundLabel(compound);
        div.innerHTML = `
            <label class="form-label">${label} (fraction molaire)</label>
            <input type="number" class="form-control composition-input" 
                   name="feed_composition" value="${(1/selectedCompounds.length).toFixed(3)}" 
                   min="0" max="1" step="0.001" required>
        `;
        container.appendChild(div);
    });
    
    normalizeCompositions();
}

function getCompoundLabel(compound) {
    const labels = {
        'benzene': 'Benzène',
        'toluene': 'Toluène',
        'o-xylene': 'o-Xylène',
        'methanol': 'Méthanol',
        'ethanol': 'Éthanol',
        'water': 'Eau'
    };
    return labels[compound] || compound;
}

function normalizeCompositions() {
    const inputs = document.querySelectorAll('.composition-input');
    const sum = Array.from(inputs).reduce((total, input) => total + parseFloat(input.value), 0);
    
    if (sum !== 1.0 && inputs.length > 0) {
        Array.from(inputs).forEach(input => {
            input.value = (parseFloat(input.value) / sum).toFixed(3);
        });
    }
}

function showAlert(message, type = 'danger') {
    const alertArea = document.getElementById('alert-area');
    const alert = document.createElement('div');
    alert.className = `alert alert-${type} alert-dismissible fade show`;
    alert.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    alertArea.appendChild(alert);
    
    setTimeout(() => {
        alert.remove();
    }, 5000);
}

async function runSimulation() {
    // Validation
    const selectedCompounds = Array.from(document.querySelectorAll('.compound-check:checked'));
    if (selectedCompounds.length < 2) {
        showAlert('Sélectionnez au moins 2 composés', 'warning');
        return;
    }
    
    // Afficher le modal de chargement
    const loadingModal = new bootstrap.Modal(document.getElementById('loadingModal'));
    loadingModal.show();
    
    try {
        const formData = new FormData(document.getElementById('simulation-form'));
        
        // Ajouter les composés sélectionnés
        selectedCompounds.forEach(checkbox => {
            formData.append('compounds', checkbox.value);
        });
        
        const response = await fetch('/simulate', {
            method: 'POST',
            body: formData
        });
        
        const results = await response.json();
        
        if (results.error) {
            showAlert(results.error, 'danger');
        } else {
            // Stocker les résultats dans le sessionStorage
            sessionStorage.setItem('simulationResults', JSON.stringify(results));
            
            // Rediriger vers la page des résultats
            window.location.href = '/results';
        }
        
    } catch (error) {
        showAlert('Erreur lors de la simulation: ' + error.message, 'danger');
    } finally {
        loadingModal.hide();
    }
}

function resetForm() {
    document.getElementById('simulation-form').reset();
    updateCompositionInputs();
    showAlert('Formulaire réinitialisé', 'info');
}

// Normaliser les compositions lorsqu'elles changent
document.addEventListener('change', function(e) {
    if (e.target.classList.contains('composition-input')) {
        normalizeCompositions();
    }
});