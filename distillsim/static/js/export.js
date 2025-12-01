document.addEventListener('DOMContentLoaded', function () {
    const btnExportCSV = document.getElementById('btnExportCSV');
    const btnExportExcel = document.getElementById('btnExportExcel');
    const btnExportPDF = document.getElementById('btnExportPDF');

    if (btnExportCSV) btnExportCSV.addEventListener('click', exportToCSV);
    if (btnExportExcel) btnExportExcel.addEventListener('click', exportToExcel);
    if (btnExportPDF) btnExportPDF.addEventListener('click', exportToPDF);

    function getSimulationData() {
        if (!window.currentSimulationResults) {
            alert("Aucun résultat de simulation disponible. Veuillez lancer une simulation d'abord.");
            return null;
        }
        return window.currentSimulationResults;
    }

    function exportToCSV() {
        const data = getSimulationData();
        if (!data) return;

        let csv = "Stage,Temperature (K),Pressure (atm),L (kmol/h),V (kmol/h)";

        if (window.selectedCompounds && window.selectedCompounds.length > 0) {
            window.selectedCompounds.forEach(comp => {
                csv += `,x_${comp.name},y_${comp.name}`;
            });
        }
        csv += "\n";

        const mesh = data.mesh;
        if (!mesh) {
            alert("Les résultats MESH ne sont pas disponibles.");
            return;
        }

        for (let i = 0; i < mesh.T.length; i++) {
            csv += `${i + 1},${mesh.T[i].toFixed(2)},1,${mesh.L[i].toFixed(2)},${mesh.V[i].toFixed(2)}`;

            if (mesh.x && mesh.x[i]) {
                mesh.x[i].forEach(x_val => {
                    csv += `,${x_val.toFixed(4)}`;
                });
            }
            if (mesh.y && mesh.y[i]) {
                mesh.y[i].forEach(y_val => {
                    csv += `,${y_val.toFixed(4)}`;
                });
            }
            csv += "\n";
        }

        downloadFile(csv, 'simulation_results.csv', 'text/csv');
    }

    async function exportToExcel() {
        const data = getSimulationData();
        if (!data) return;

        const exportData = {
            results: data,
            compounds: window.selectedCompounds || [],
            inputs: getInputs()
        };

        try {
            const response = await fetch('/api/export/excel', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(exportData)
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `simulation_${new Date().toISOString().slice(0, 10)}.xlsx`;
                document.body.appendChild(a);
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
            } else {
                const errorText = await response.text();
                alert(`Erreur lors de l'export Excel: ${errorText}`);
            }
        } catch (e) {
            console.error(e);
            alert(`Erreur réseau lors de l'export Excel: ${e.message}`);
        }
    }

    async function exportToPDF() {
        const data = getSimulationData();
        if (!data) return;

        // Create a hidden div for plotting
        const hiddenDiv = document.createElement('div');
        hiddenDiv.style.display = 'none'; // Or visibility hidden to ensure rendering? Plotly needs dimensions.
        // Actually Plotly needs the div to be in DOM and have size.
        hiddenDiv.style.position = 'absolute';
        hiddenDiv.style.left = '-9999px';
        hiddenDiv.style.width = '800px';
        hiddenDiv.style.height = '600px';
        document.body.appendChild(hiddenDiv);

        const graphImages = [];
        const graphTypes = [
            { type: 'temp', title: 'Profil de Température' },
            { type: 'comp_stacked', title: 'Profils de Composition' },
            { type: 'flows', title: 'Profils de Débits' }
        ];

        try {
            for (const g of graphTypes) {
                const { traces, layout } = generateGraphData(g.type, data);
                await Plotly.newPlot(hiddenDiv, traces, layout);
                const img = await Plotly.toImage(hiddenDiv, { format: 'png', width: 800, height: 600 });
                graphImages.push({ title: g.title, image: img });
            }
        } catch (e) {
            console.warn("Error generating graph images:", e);
        } finally {
            document.body.removeChild(hiddenDiv);
        }

        const exportData = {
            results: data,
            compounds: window.selectedCompounds || [],
            inputs: getInputs(),
            graph_images: graphImages
        };

        try {
            const response = await fetch('/api/export/pdf', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(exportData)
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                window.open(url, '_blank');
                setTimeout(() => window.URL.revokeObjectURL(url), 60000);
            } else {
                const errorText = await response.text();
                alert(`Erreur lors de l'export PDF: ${errorText}`);
            }
        } catch (e) {
            console.error(e);
            alert(`Erreur réseau lors de l'export PDF: ${e.message}`);
        }
    }

    function getInputs() {
        return {
            feed_rate: parseFloat(document.getElementById('feed_rate')?.value) || 100,
            unit_feed: document.getElementById('unit_feed')?.value || 'kmol/h',
            q: parseFloat(document.getElementById('feed-q')?.value) || 1,
            pressure: parseFloat(document.getElementById('pressure')?.value) || 1,
            unit_pressure: document.getElementById('unit_pressure')?.value || 'atm',
            recovery_lk: parseFloat(document.querySelector('input[name="recovery_lk"]')?.value) || 0.95,
            recovery_hk: parseFloat(document.querySelector('input[name="recovery_hk"]')?.value) || 0.95,
            r_factor: parseFloat(document.querySelector('input[name="r_factor"]')?.value) || 1.3
        };
    }

    function generateGraphData(type, data) {
        const mesh = data.mesh;
        const stages = Array.from({ length: mesh.T.length }, (_, i) => i + 1);
        const compounds = window.selectedCompounds || [];
        const traces = [];
        let layout = {
            title: { text: '', font: { size: 18 } },
            xaxis: { title: 'Numéro de Plateau', showgrid: true },
            yaxis: { title: '', showgrid: true },
            plot_bgcolor: '#fafafa',
            paper_bgcolor: 'white'
        };

        // Feed stage line helper
        const addFeedLine = () => {
            if (data.shortcut && data.shortcut.feed_stage) {
                const fs = data.shortcut.feed_stage;
                layout.shapes = [{
                    type: 'line', x0: fs, x1: fs, y0: 0, y1: 1, yref: 'paper',
                    line: { color: '#00bfff', width: 2, dash: 'dash' }
                }];
                layout.annotations = [{
                    x: fs, y: 1, yref: 'paper', text: 'Alimentation',
                    showarrow: false, yshift: 10, font: { color: '#00bfff', size: 12 }
                }];
            }
        };

        if (type === 'temp') {
            traces.push({
                x: stages,
                y: mesh.T.map(t => t - 273.15),
                type: 'scatter', mode: 'lines+markers',
                name: 'Température', line: { color: '#ff6b6b', width: 3 }
            });
            layout.title.text = 'Profil de Température';
            layout.yaxis.title = 'Température (°C)';
            addFeedLine();
        }
        else if (type === 'comp_stacked') {
            const colors = ['#FFD700', '#90EE90', '#00CED1'];
            compounds.forEach((comp, i) => {
                traces.push({
                    x: stages, y: mesh.x.map(row => row[i]),
                    type: 'scatter', mode: 'lines+markers',
                    name: `${comp.name} (Liq)`,
                    line: { width: 2.5, color: colors[i % colors.length] }
                });
                traces.push({
                    x: stages, y: mesh.y.map(row => row[i]),
                    type: 'scatter', mode: 'lines+markers',
                    name: `${comp.name} (Vap)`,
                    line: { width: 2.5, color: colors[i % colors.length], dash: 'dot' },
                    marker: { symbol: 'circle-open' }
                });
            });
            layout.title.text = 'Profils de Composition';
            layout.yaxis.title = 'Fraction Molaire';
            addFeedLine();
        }
        else if (type === 'flows') {
            traces.push({
                x: stages, y: mesh.L,
                type: 'scatter', mode: 'lines+markers',
                name: 'Débit Liquide (L)', line: { color: '#2196F3', width: 3 }
            });
            traces.push({
                x: stages, y: mesh.V,
                type: 'scatter', mode: 'lines+markers',
                name: 'Débit Vapeur (V)', line: { color: '#ff6b6b', width: 3 }
            });
            layout.title.text = 'Profils de Débits';
            layout.yaxis.title = 'Débit Molaire (kmol/h)';
            addFeedLine();
        }

        return { traces, layout };
    }

    function downloadFile(content, fileName, mimeType) {
        const a = document.createElement('a');
        const blob = new Blob([content], { type: mimeType });
        const url = URL.createObjectURL(blob);
        a.href = url;
        a.download = fileName;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    }
});
