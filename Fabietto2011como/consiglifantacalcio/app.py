<!DOCTYPE html>
<html lang="it">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>⚽ 100%SerieA&SerieB FANTACONSIGLI</title>
    <style>
        * { box-sizing: border-box; }
        body { 
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; 
            background: linear-gradient(135deg, #111827 0%, #1e1b4b 100%); 
            margin: 0; padding: 15px; display: flex; justify-content: center; align-items: center; min-height: 100vh;
        }
        .card { 
            background: #ffffff; padding: 25px; border-radius: 20px; 
            box-shadow: 0 10px 30px rgba(0,0,0,0.3); width: 100%; max-width: 460px; border: 3px solid #facc15;
        }
        h1 { color: #111827; margin: 0; text-align: center; font-size: 24px; font-weight: 900; }
        h1 span { color: #cca108; }
        .banner { background: #facc15; color: #000000; padding: 10px; text-align: center; font-weight: bold; border-radius: 8px; font-size: 13px; margin: 15px 0; }
        textarea { 
            width: 100%; height: 110px; border: 2px solid #e5e7eb; border-radius: 12px; 
            padding: 12px; font-size: 16px; resize: none; margin-top: 10px;
        }
        button { 
            width: 100%; background: #111827; color: #facc15; border: none; padding: 14px; 
            border-radius: 12px; font-size: 16px; font-weight: bold; cursor: pointer; margin-top: 12px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.2);
        }
        button:hover { background: #1f2937; }
        .output { 
            margin-top: 15px; padding: 15px; background: #f3f4f6; border-left: 5px solid #facc15; 
            border-radius: 8px; font-size: 15px; line-height: 1.6; color: #374151; white-space: pre-line; display: none; 
        }
    </style>
</head>
<body>

<div class="card">
    <h1>⚽ Fanta<span>Consigli</span> IA</h1>
    <div class="banner">🏆 ISCRIVITI PER SALVARE LA ROSA PER LA PROSSIMA VOLTA!</div>
    <textarea id="domanda" placeholder="Es: Chi schiero tra Lookman e Lautaro questo weekend?"></textarea>
    <button onclick="chiediIA()">Chiedi Consiglio</button>
    <div id="risposta" class="output"></div>
</div>

<script>
async function chiediIA() {
    const domanda = document.getElementById('domanda').value;
    const rispostaDiv = document.getElementById('risposta');
    if (!domanda) return alert("Inserisci una domanda per l'IA!");

    rispostaDiv.style.display = "block";
    rispostaDiv.innerText = "🏃‍♂️ L'esperto sta analizzando la giornata di Serie A...";

    try {
        const response = await fetch("https://huggingface.co", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                inputs: `<|system|>\nSei il consulente ufficiale di '100%SerieA&SerieB FANTACONSIGLI' per la stagione 2026/2027. Rispondi solo per la modalità CLASSIC. Dai consigli precisi, motivati e divertenti su chi schierare.</s>\n<|user|>\n${domanda}</s>\n<|assistant|>\n`,
                parameters: { max_new_tokens: 300, temperature: 0.7 }
            })
        });

        const data = await response.json();
        if (data && data.generated_text) {
            const testo = data.generated_text;
            rispostaDiv.innerText = testo.split("<|assistant|>\n")[1] || testo;
        } else {
            rispostaDiv.innerText = "I server sono leggermente carichi. Riprova tra 5 secondi!";
        }
    } catch (error) {
        rispostaDiv.innerText = "Errore di caricamento dati. Riprova.";
    }
}
</script>

</body>
</html>
