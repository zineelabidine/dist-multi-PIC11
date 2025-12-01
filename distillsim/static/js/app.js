document.addEventListener('DOMContentLoaded', function () {

    // --- State (Global for export.js) ---
    window.selectedCompounds = [];
    window.currentSimulationResults = null;

    let selectedCompounds = window.selectedCompounds;
    let currentSimulationResults = window.currentSimulationResults;

    // --- Elements ---
    const compoundSearch = document.getElementById('compoundSearch');
    const searchResults = document.getElementById('searchResults');
    const btnAddCompound = document.getElementById('btnAddCompound');
    const selectedCompoundsContainer = document.getElementById('selectedCompounds');
    const simulationForm = document.getElementById('simulationForm');
    const btnLoadExample = document.getElementById('btnLoadExample');
    const loadingOverlay = document.getElementById('loading-overlay');
    const resultsArea = document.getElementById('resultsArea');
    const initialState = document.getElementById('initialState');

    // Graph Elements
    const btnPlotGraph = document.getElementById('btnPlotGraph');
    const graphSelector = document.getElementById('graphSelector');

    // --- Event Listeners ---

    // Autocomplete
    compoundSearch.addEventListener('input', debounce(async (e) => {
        const query = e.target.value.trim();
        if (query.length < 2) {
            searchResults.style.display = 'none';
            return;
        }

        try {
            const response = await fetch(`/api/search_compound?q=${encodeURIComponent(query)}`);
            const results = await response.json();

            searchResults.innerHTML = '';
            if (results.length > 0) {
                results.forEach(name => {
                    const item = document.createElement('button');
                    item.type = 'button';
                    item.className = 'list-group-item list-group-item-action';
                    item.textContent = name;
                    item.onclick = () => {
                        addCompound(name);
                        compoundSearch.value = '';
                        searchResults.style.display = 'none';
                    };
                    searchResults.appendChild(item);
                });
                searchResults.style.display = 'block';
            } else {
                searchResults.style.display = 'none';
            }
        } catch (error) {
            console.error(error);
        }
    }, 300));

    // Hide search results when clicking outside
    document.addEventListener('click', (e) => {
        if (!compoundSearch.contains(e.target) && !searchResults.contains(e.target)) {
            searchResults.style.display = 'none';
        }
    });

    btnAddCompound.addEventListener('click', () => {
        const name = compoundSearch.value.trim();
        if (name) addCompound(name);
    });

    compoundSearch.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            const name = compoundSearch.value.trim();
            if (name) addCompound(name);
        }
    });

    btnLoadExample.addEventListener('click', loadExampleBTX);

    simulationForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        if (selectedCompounds.length < 2) {
            alert("Veuillez sélectionner au moins 2 composés.");
            return;
        }
        await runSimulation();
    });

    btnPlotGraph.addEventListener('click', () => {
        if (currentSimulationResults && currentSimulationResults.mesh) {
            plotSelectedGraph();
        } else {
            alert("Veuillez d'abord lancer une simulation avec MESH.");
        }
    });

    // --- Functions ---

    function debounce(func, wait) {
        let timeout;
        return function (...args) {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }


    async function addCompound(name) {
        // Check if already added
        if (selectedCompounds.some(c => c.name.toLowerCase() === name.toLowerCase())) {
            alert("Ce composé est déjà ajouté.");
            return;
        }

        try {
            const response = await fetch(`/api/compound_info?name=${encodeURIComponent(name)}`);
            const data = await response.json();

            if (response.ok) {
                // Add to state
                const compound = {
                    ...data,
                    composition: 0 // Default
                };
                selectedCompounds.push(compound);
                renderCompounds();
                updateCompositions(); // Auto-balance
            } else {
                alert("Composé non trouvé: " + (data.error || "Erreur inconnue"));
            }
        } catch (error) {
            console.error(error);
            alert("Erreur réseau lors de la recherche du composé.");
        }
    }

    function removeCompound(index) {
        selectedCompounds.splice(index, 1);
        renderCompounds();
        updateCompositions();
    }

    function renderCompounds() {
        selectedCompoundsContainer.innerHTML = '';
        selectedCompounds.forEach((comp, index) => {
            const div = document.createElement('div');
            div.className = 'compound-item';
            div.innerHTML = `
                <div>
                    <strong>${comp.name}</strong>
                    <div class="compound-info">Tb: ${comp.tb.toFixed(1)}°C</div>
                </div>
                <div class="d-flex align-items-center gap-2">
                    <div class="input-group input-group-sm" style="width: 100px;">
                        <input type="number" class="form-control composition-input" 
                               data-index="${index}" value="${(comp.composition * 100).toFixed(1)}" 
                               step="0.1" min="0" max="100">
                        <span class="input-group-text">%</span>
                    </div>
                    <button type="button" class="btn btn-sm btn-outline-danger btn-remove" data-index="${index}">
                        <i class="fa-solid fa-times"></i>
                    </button>
                </div>
            `;
            selectedCompoundsContainer.appendChild(div);
        });

        // Re-attach listeners
        document.querySelectorAll('.btn-remove').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const idx = parseInt(e.currentTarget.dataset.index);
                removeCompound(idx);
            });
        });

        document.querySelectorAll('.composition-input').forEach(input => {
            input.addEventListener('change', (e) => {
                const idx = parseInt(e.currentTarget.dataset.index);
                let val = parseFloat(e.target.value);
                if (isNaN(val)) val = 0;
                selectedCompounds[idx].composition = val / 100.0;
            });
        });
    }

    function updateCompositions() {
        // Simple auto-balance: equal split
        if (selectedCompounds.length > 0) {
            const val = 1.0 / selectedCompounds.length;
            selectedCompounds.forEach(c => c.composition = val);
            renderCompounds();
        }
    }

    async function loadExampleBTX() {
        console.log("Loading Example BTX...");
        // Clear array without breaking reference
        selectedCompounds.length = 0;

        const btx = ['Benzene', 'Toluene', 'o-Xylene'];
        loadingOverlay.style.display = 'flex';

        try {
            for (const name of btx) {
                try {
                    const response = await fetch(`/api/compound_info?name=${encodeURIComponent(name)}`);
                    if (response.ok) {
                        const data = await response.json();
                        selectedCompounds.push({ ...data, composition: 1 / 3 });
                    } else {
                        console.error(`Failed to load ${name}`);
                    }
                } catch (err) {
                    console.error(`Error loading ${name}:`, err);
                }
            }
            renderCompounds();
        } catch (error) {
            console.error("Error loading example:", error);
            alert("Erreur lors du chargement de l'exemple.");
        } finally {
            loadingOverlay.style.display = 'none';
        }
    }

    async function runSimulation() {
        loadingOverlay.style.display = 'flex';

        // Gather form data
        const formData = new FormData(simulationForm);
        const requestData = {
            compounds: selectedCompounds,
            feed_rate: formData.get('feed_rate'),
            q: formData.get('q'),
            pressure: formData.get('pressure'),
            recovery_lk: formData.get('recovery_lk'),
            recovery_hk: formData.get('recovery_hk'),
            run_mesh: formData.get('run_mesh') === 'on',
            r_factor: formData.get('r_factor'),
            units: {
                feed: formData.get('unit_feed'),
                pressure: formData.get('unit_pressure')
            }
        };

        try {
            const response = await fetch('/api/simulate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(requestData)
            });

            const result = await response.json();

            if (result.success) {
                currentSimulationResults = result;
                displayResults(result);
            } else {
                alert("Erreur simulation: " + result.error);
            }
        } catch (error) {
            console.error(error);
            alert("Erreur critique lors de la simulation.");
        } finally {
            loadingOverlay.style.display = 'none';
        }
    }

    function displayResults(data) {
        // Update global state for export.js
        window.currentSimulationResults = data;
        currentSimulationResults = data; // Keep local ref if needed

        initialState.style.display = 'none';
        resultsArea.style.display = 'block';

        const sc = data.shortcut;

        // Summary - Only update elements that exist
        document.getElementById('res_F').textContent = parseFloat(simulationForm.elements['feed_rate'].value).toFixed(1);
        document.getElementById('res_D').textContent = sc.D.toFixed(2);
        document.getElementById('res_B').textContent = sc.B.toFixed(2);

        // Table
        const tbody = document.querySelector('#compositionTable tbody');
        tbody.innerHTML = '';
        selectedCompounds.forEach((comp, i) => {
            const row = `
                <tr>
                    <td>${comp.name}</td>
                    <td>${(selectedCompounds[i].composition * 100).toFixed(1)}%</td>
                    <td>${(sc.x_D[i] * 100).toFixed(1)}%</td>
                    <td>${(sc.x_B[i] * 100).toFixed(1)}%</td>
                </tr>
            `;
            tbody.innerHTML += row;
        });

        // Design details
        document.getElementById('val_N_min').textContent = sc.N_min.toFixed(1);
        document.getElementById('val_R_min').textContent = sc.R_min.toFixed(2);
        document.getElementById('val_N_theo').textContent = sc.N_theo.toFixed(1);
        document.getElementById('val_N_real').textContent = sc.N_real;
        document.getElementById('val_Feed_Stage').textContent = sc.feed_stage;

        // Energy Analysis (MESH)
        if (data.mesh && data.mesh.Q_c !== undefined) {
            // Convert J/h to kW (1 J/h = 1/3.6e6 kW)
            const Qc_kW = data.mesh.Q_c / 3600000;
            const Qr_kW = data.mesh.Q_r / 3600000;

            document.getElementById('val_Qc').textContent = Qc_kW.toFixed(2);
            document.getElementById('val_Qr').textContent = Qr_kW.toFixed(2);

            // Display both feed stages
            document.getElementById('val_Feed_Kirkbride').textContent = sc.feed_stage;
            document.getElementById('val_Feed_Optimal').textContent = data.mesh.optimal_feed_stage || '-';

            document.getElementById('energyCard').style.display = 'block';
        } else {
            document.getElementById('energyCard').style.display = 'none';
        }

        // Auto-plot temperature if MESH data available
        if (data.mesh) {
            // Switch to profiles tab and plot
            document.getElementById('profiles-tab').click();
            setTimeout(() => plotSelectedGraph(), 100);
        }
    }

    function plotSelectedGraph() {
        const type = graphSelector.value;
        const mesh = currentSimulationResults.mesh;
        const stages = Array.from({ length: mesh.T.length }, (_, i) => i + 1);

        // For composition, show side-by-side liquid and vapor
        if (type === 'comp_dual') {
            plotDualComposition(mesh, stages);
            return;
        }

        let traces = [];
        let layout = {
            title: {
                text: '',
                font: { size: 18, family: 'Inter, sans-serif' }
            },
            xaxis: {
                title: 'Numéro de Plateau',
                showgrid: true,
                gridcolor: '#e0e0e0',
                zeroline: false
            },
            yaxis: {
                title: '',
                showgrid: true,
                gridcolor: '#e0e0e0',
                zeroline: false
            },
            margin: { t: 50, b: 60, l: 70, r: 20 },
            hovermode: 'closest',
            plot_bgcolor: '#fafafa',
            paper_bgcolor: 'white',
            font: { family: 'Inter, sans-serif' }
        };

        if (type === 'temp') {
            traces.push({
                x: stages,
                y: mesh.T.map(t => t - 273.15),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Température',
                line: { color: '#ff6b6b', width: 3 },
                marker: { size: 6, color: '#ff6b6b' }
            });
            layout.title.text = 'Profil de Température dans la Colonne';
            layout.yaxis.title = 'Température (°C)';

            // Add feed stage marker
            if (currentSimulationResults.shortcut && currentSimulationResults.shortcut.feed_stage) {
                layout.shapes = [{
                    type: 'line',
                    x0: currentSimulationResults.shortcut.feed_stage,
                    x1: currentSimulationResults.shortcut.feed_stage,
                    y0: 0,
                    y1: 1,
                    yref: 'paper',
                    line: { color: '#00bfff', width: 2, dash: 'dash' }
                }];
                layout.annotations = [{
                    x: currentSimulationResults.shortcut.feed_stage,
                    y: 1,
                    yref: 'paper',
                    text: 'Alimentation',
                    showarrow: false,
                    yshift: 10,
                    font: { color: '#00bfff', size: 12 }
                }];
            }
        }
        else if (type === 'comp_liq') {
            const colors = ['#FFD700', '#90EE90', '#00CED1'];
            selectedCompounds.forEach((comp, i) => {
                traces.push({
                    x: stages,
                    y: mesh.x.map(row => row[i]),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: comp.name,
                    line: { width: 2.5, color: colors[i % colors.length] },
                    marker: { size: 5 }
                });
            });
            layout.title.text = 'Profil de Composition - Phase Liquide';
            layout.yaxis.title = 'Fraction Molaire Liquide (x)';

            // Add feed stage marker
            if (currentSimulationResults.shortcut && currentSimulationResults.shortcut.feed_stage) {
                const fs = currentSimulationResults.shortcut.feed_stage;
                layout.shapes = [{
                    type: 'line',
                    x0: fs, x1: fs,
                    y0: 0, y1: 1,
                    yref: 'paper',
                    line: { color: '#00bfff', width: 2, dash: 'dash' }
                }];
                layout.annotations = [{
                    x: fs, y: 1, yref: 'paper',
                    text: 'Alimentation', showarrow: false,
                    yshift: 10, font: { color: '#00bfff', size: 12 }
                }];
            }
        }
        else if (type === 'comp_vap') {
            const colors = ['#FFD700', '#90EE90', '#00CED1'];
            selectedCompounds.forEach((comp, i) => {
                traces.push({
                    x: stages,
                    y: mesh.y.map(row => row[i]),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: comp.name,
                    line: { width: 2.5, color: colors[i % colors.length] },
                    marker: { size: 5 }
                });
            });
            layout.title.text = 'Profil de Composition - Phase Vapeur';
            layout.yaxis.title = 'Fraction Molaire Vapeur (y)';

            // Add feed stage marker
            if (currentSimulationResults.shortcut && currentSimulationResults.shortcut.feed_stage) {
                const fs = currentSimulationResults.shortcut.feed_stage;
                layout.shapes = [{
                    type: 'line',
                    x0: fs, x1: fs,
                    y0: 0, y1: 1,
                    yref: 'paper',
                    line: { color: '#00bfff', width: 2, dash: 'dash' }
                }];
                layout.annotations = [{
                    x: fs, y: 1, yref: 'paper',
                    text: 'Alimentation', showarrow: false,
                    yshift: 10, font: { color: '#00bfff', size: 12 }
                }];
            }
        }
        else if (type === 'comp_stacked') {
            const colors = ['#FFD700', '#90EE90', '#00CED1'];
            selectedCompounds.forEach((comp, i) => {
                // Liquid (Solid lines)
                traces.push({
                    x: stages,
                    y: mesh.x.map(row => row[i]),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: `${comp.name} (Liq)`,
                    line: { width: 2.5, color: colors[i % colors.length] },
                    marker: { size: 5 }
                });
                // Vapor (Dashed lines)
                traces.push({
                    x: stages,
                    y: mesh.y.map(row => row[i]),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: `${comp.name} (Vap)`,
                    line: { width: 2.5, color: colors[i % colors.length], dash: 'dot' },
                    marker: { size: 5, symbol: 'circle-open' }
                });
            });
            layout.title.text = 'Profils de Composition (Liquide & Vapeur)';
            layout.yaxis.title = 'Fraction Molaire';

            // Add feed stage marker
            if (currentSimulationResults.shortcut && currentSimulationResults.shortcut.feed_stage) {
                const fs = currentSimulationResults.shortcut.feed_stage;
                layout.shapes = [{
                    type: 'line',
                    x0: fs, x1: fs,
                    y0: 0, y1: 1,
                    yref: 'paper',
                    line: { color: '#00bfff', width: 2, dash: 'dash' }
                }];
                layout.annotations = [{
                    x: fs, y: 1, yref: 'paper',
                    text: 'Alimentation', showarrow: false,
                    yshift: 10, font: { color: '#00bfff', size: 12 }
                }];
            }
        }
        else if (type === 'flows') {
            traces.push({
                x: stages,
                y: mesh.L,
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Débit Liquide (L)',
                line: { color: '#2196F3', width: 3 },
                marker: { size: 6 }
            });
            traces.push({
                x: stages,
                y: mesh.V,
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Débit Vapeur (V)',
                line: { color: '#ff6b6b', width: 3 },
                marker: { size: 6 }
            });
            layout.title.text = 'Profils de Débits Molaires';
            layout.yaxis.title = 'Débit Molaire (kmol/h)';
        }

        Plotly.newPlot('mainPlot', traces, layout, { responsive: true });
    }

    function plotDualComposition(mesh, stages) {
        const colors = ['#FFD700', '#90EE90', '#00CED1'];

        // Create two subplots side by side
        const tracesLiq = [];
        const tracesVap = [];

        selectedCompounds.forEach((comp, i) => {
            tracesLiq.push({
                x: mesh.x.map(row => row[i]),
                y: stages,
                type: 'scatter',
                mode: 'lines+markers',
                name: comp.name,
                line: { width: 2.5, color: colors[i % colors.length] },
                marker: { size: 5 },
                xaxis: 'x1',
                yaxis: 'y1'
            });

            tracesVap.push({
                x: mesh.y.map(row => row[i]),
                y: stages,
                type: 'scatter',
                mode: 'lines+markers',
                name: comp.name,
                line: { width: 2.5, color: colors[i % colors.length] },
                marker: { size: 5 },
                xaxis: 'x2',
                yaxis: 'y2',
                showlegend: false
            });
        });

        // Add feed stage line to both
        const feedStage = currentSimulationResults.shortcut.feed_stage;

        const layout = {
            title: {
                text: 'Profils de Composition dans la Colonne',
                font: { size: 20, family: 'Inter, sans-serif' }
            },
            grid: { rows: 1, columns: 2, pattern: 'independent' },
            xaxis: {
                title: 'Fraction molaire liquide (x)',
                domain: [0, 0.45],
                showgrid: true,
                gridcolor: '#e0e0e0'
            },
            yaxis: {
                title: 'Numéro de plateau',
                autorange: 'reversed',
                showgrid: true,
                gridcolor: '#e0e0e0'
            },
            xaxis2: {
                title: 'Fraction molaire vapeur (y)',
                domain: [0.55, 1],
                showgrid: true,
                gridcolor: '#e0e0e0'
            },
            yaxis2: {
                anchor: 'x2',
                autorange: 'reversed',
                showgrid: true,
                gridcolor: '#e0e0e0'
            },
            annotations: [
                {
                    text: 'Phase Liquide',
                    xref: 'paper',
                    yref: 'paper',
                    x: 0.225,
                    y: 1.05,
                    xanchor: 'center',
                    showarrow: false,
                    font: { size: 16, weight: 'bold' }
                },
                {
                    text: 'Phase Vapeur',
                    xref: 'paper',
                    yref: 'paper',
                    x: 0.775,
                    y: 1.05,
                    xanchor: 'center',
                    showarrow: false,
                    font: { size: 16, weight: 'bold' }
                }
            ],
            shapes: [
                {
                    type: 'line',
                    x0: 0,
                    x1: 1,
                    xref: 'paper',
                    y0: feedStage,
                    y1: feedStage,
                    yref: 'y1',
                    line: { color: 'blue', width: 2, dash: 'dash' }
                },
                {
                    type: 'line',
                    x0: 0,
                    x1: 1,
                    xref: 'paper',
                    y0: feedStage,
                    y1: feedStage,
                    yref: 'y2',
                    line: { color: 'blue', width: 2, dash: 'dash' }
                }
            ],
            margin: { t: 80, b: 60, l: 70, r: 20 },
            plot_bgcolor: '#fafafa',
            paper_bgcolor: 'white',
            font: { family: 'Inter, sans-serif' }
        };

        Plotly.newPlot('mainPlot', [...tracesLiq, ...tracesVap], layout, { responsive: true });
    }
});
