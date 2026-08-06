# -*- coding: utf-8 -*-
"""
Simple Fenix‑style theme utilities for Gradio.
"""

import gradio as gr

# Minimal CSS that follows the visual guidelines (white background, blue accents)
FENIX_CSS = """
/* ---------------------------------------------------------------
   PALETA UNICA DE TODA LA WEB — tres estados, un solo lenguaje visual:
     ORO       (#FFD700) -> reposo / en espera / cerrado
     ZAFIRO    (#0F52BA) -> brillando / en curso / trabajando
     LUZ VIVA  (#FFFFFF) -> sellado / completo / consumado
   Todo lo demas (fondo, cabecera, botones, puertas) bebe de estos
   tres colores para que no haya desentono entre secciones.
   --------------------------------------------------------------- */
:root {
    --color-oro: #FFD700;
    --color-oro-suave: #FFF3C4;
    --color-zafiro: #0F52BA;
    --color-zafiro-claro: #8ec9ff;
    --color-luz-viva: #FFFFFF;
    --color-luz-viva-calida: #FFFDF5;
}

/* ---------------------------------------------------------------
   Fondo celestial para TODA la web (no solo el panel del Reino):
   cielo nocturno morado/negro con estrellas doradas parpadeando,
   enmarcado por un filo oro-zafiro para que la pagina entera
   respire el mismo aire que las puertas.
   --------------------------------------------------------------- */
html, body, gradio-app, .gradio-container, .dark, .gradio-container.dark {
    background: radial-gradient(ellipse at top, #1b1035 0%, #0c0720 45%, #05010f 100%) !important;
    background-attachment: fixed !important;
    color: #e4d9ff !important;
}
.gradio-container {
    border: 1px solid var(--color-zafiro);
    box-shadow: 0 0 40px 6px #FFD70022 inset, 0 0 60px 10px #0F52BA22 inset !important;
}
body::before {
    content: "";
    position: fixed;
    inset: 0;
    z-index: 0;
    pointer-events: none;
    background-image:
        radial-gradient(2px 2px at 12% 18%, #FFD700cc 0%, transparent 60%),
        radial-gradient(1.5px 1.5px at 28% 62%, #ffffffbb 0%, transparent 60%),
        radial-gradient(2px 2px at 47% 30%, #8ec9ffcc 0%, transparent 60%),
        radial-gradient(1.5px 1.5px at 63% 78%, #FFD700aa 0%, transparent 60%),
        radial-gradient(2px 2px at 81% 22%, #ffffffbb 0%, transparent 60%),
        radial-gradient(1.5px 1.5px at 92% 55%, #8ec9ffcc 0%, transparent 60%),
        radial-gradient(2px 2px at 8% 85%, #FFD700aa 0%, transparent 60%),
        radial-gradient(1.5px 1.5px at 70% 10%, #ffffffaa 0%, transparent 60%);
    animation: reino-estrellas 4s ease-in-out infinite alternate;
}
@keyframes reino-estrellas {
    from { opacity: 0.5; }
    to   { opacity: 1; }
}
h1, .fenix-header { color: var(--color-oro); text-align: center; text-shadow: 0 0 10px #FFD70055; }
label, .gr-label, span, p, .prose { color: #e4d9ff; }
.fenix-footer { font-size: 0.85rem; text-align: center; margin-top: 2rem; color: #b7a9e0; }

/* Cualquier boton "primary"/"stop" de Gradio en el resto de la app
   toma el mismo zafiro-brillando, para que ningun panel desentone
   con el Reino de las 12 Puertas. */
button.primary, button.stop, .gr-button-primary {
    border: 1px solid var(--color-zafiro) !important;
    box-shadow: 0 0 14px 2px #0F52BA44 !important;
}

/* ---------------------------------------------------------------
   Circulo Sagrado - seccion de cierre ceremonial de la traduccion.
   Zafiro (#0F52BA) + blanco luz (#F7FAFF), con un resplandor suave.
   --------------------------------------------------------------- */
.circulo-sagrado-caja {
    background: radial-gradient(circle at 50% 0%, #0F52BA33 0%, #0c0720 70%);
    border: 1px solid #0F52BA33;
    border-radius: 18px;
    padding: 1.5rem;
    text-align: center;
}
.circulo-sagrado-hebreo {
    direction: rtl;
    font-size: 1.4rem;
    color: #0F3D91;
    margin: 0.5rem 0 0.25rem 0;
}
.circulo-sagrado-translit {
    color: #4a6fa5;
    font-style: italic;
    margin-bottom: 1rem;
}
.circulo-sagrado-btn {
    background: linear-gradient(135deg, #F7FAFF 0%, #BFD7FF 35%, #0F52BA 100%) !important;
    color: #0A2E63 !important;
    font-weight: 700 !important;
    font-size: 1.05rem !important;
    border: 1px solid #0F52BA !important;
    border-radius: 999px !important;
    padding: 0.9rem 1.6rem !important;
    box-shadow: 0 0 18px 3px #0F52BA55, 0 0 40px 10px #ffffffaa inset !important;
    transition: box-shadow 0.3s ease, transform 0.15s ease;
}
.circulo-sagrado-btn:hover {
    box-shadow: 0 0 26px 6px #0F52BA88, 0 0 55px 14px #ffffffcc inset !important;
    transform: translateY(-1px);
}

/* ---------------------------------------------------------------
   Reino de las 12 Puertas — mismo lenguaje de tres estados que el
   resto de la web:
     - cerrada  -> ORO en reposo (dorado apagado, brillo tenue)
     - abierta  -> ZAFIRO brillando (paso ya completado, en curso)
     - dorada*  -> LUZ VIVA (*el nombre de la clase no cambia por
                   compatibilidad con reino_puertas.py, pero ahora
                   pinta blanco vivo: es el estado de "Circulo
                   Sellado", el mas alto de los tres)
   --------------------------------------------------------------- */
.reino-container {
    background: radial-gradient(ellipse at top, #1b1035 0%, #05010f 75%);
    border: 1px solid var(--color-zafiro);
    border-radius: 22px;
    padding: 1.8rem 1.2rem;
    margin: 1rem 0 1.5rem 0;
    box-shadow: 0 0 50px #00000099 inset, 0 0 30px 4px #FFD70022;
}
.reino-titulo {
    text-align: center;
    color: var(--color-oro);
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1.5rem;
    letter-spacing: 2px;
    text-shadow: 0 0 14px #FFD70066;
    margin-bottom: 0.2rem;
}
.reino-subtitulo {
    text-align: center;
    color: #b7a9e0;
    font-size: 0.85rem;
    font-style: italic;
    margin-bottom: 1.2rem;
}
.puertas-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(85px, 1fr));
    gap: 12px;
}
.puerta {
    position: relative;
    text-align: center;
    padding: 12px 4px 8px 4px;
    border-radius: 12px 12px 5px 5px;
    transition: box-shadow 0.6s ease, border-color 0.6s ease, opacity 0.6s ease, filter 0.6s ease, background 0.6s ease;
    animation: reino-entrada 0.8s ease-out backwards, reino-flotar 3.6s ease-in-out infinite;
}

/* Reposo: ORO tenue -- cerrada, esperando su turno */
.puerta-cerrada {
    border: 2px solid #7a5f10;
    background: linear-gradient(180deg, #3a2e08 0%, #1a1404 100%);
    opacity: 0.85;
    filter: none;
    box-shadow: 0 0 10px 2px #FFD70033, 0 0 22px 6px #FFD7001a inset;
    animation: reino-entrada 0.8s ease-out backwards,
               reino-flotar 3.6s ease-in-out infinite,
               reino-brillo-oro-reposo 3s ease-in-out infinite alternate;
}

/* Brillando: ZAFIRO -- paso ya completado, puerta abierta */
.puerta-abierta {
    border: 2px solid var(--color-zafiro);
    background: linear-gradient(180deg, #12306b 0%, #0a1a3a 100%);
    opacity: 1;
    filter: none;
    box-shadow: 0 0 18px 4px #0F52BA88, 0 0 38px 10px #8ec9ff44 inset;
    animation: reino-entrada 0.8s ease-out backwards,
               reino-flotar 3.6s ease-in-out infinite,
               reino-brillo-zafiro 2.2s ease-in-out infinite alternate,
               reino-vaiven 2.6s ease-in-out infinite;
}

/* Sellado: LUZ VIVA -- las 12 puertas encendidas en blanco cuando
   se Sella el Circulo (clase historica "puerta-dorada", ahora blanca) */
.puerta-dorada {
    border-color: var(--color-luz-viva) !important;
    background: linear-gradient(180deg, #ffffff 0%, #cfd8ff 55%, #8ec9ff 100%) !important;
    opacity: 1 !important;
    filter: none !important;
    box-shadow: 0 0 34px 10px #ffffffee, 0 0 60px 20px #ffffffaa inset !important;
    animation: reino-entrada 0.8s ease-out backwards,
               reino-flotar 3.6s ease-in-out infinite,
               reino-brillo-luz-viva 1.3s ease-in-out infinite alternate,
               reino-vaiven 1.8s ease-in-out infinite;
}
/* Entrada escalonada: cada puerta flota hacia arriba una despues de otra */
.puertas-grid .puerta:nth-child(1)  { animation-delay: 0.00s; }
.puertas-grid .puerta:nth-child(2)  { animation-delay: 0.10s; }
.puertas-grid .puerta:nth-child(3)  { animation-delay: 0.20s; }
.puertas-grid .puerta:nth-child(4)  { animation-delay: 0.30s; }
.puertas-grid .puerta:nth-child(5)  { animation-delay: 0.40s; }
.puertas-grid .puerta:nth-child(6)  { animation-delay: 0.50s; }
.puertas-grid .puerta:nth-child(7)  { animation-delay: 0.60s; }
.puertas-grid .puerta:nth-child(8)  { animation-delay: 0.70s; }
.puertas-grid .puerta:nth-child(9)  { animation-delay: 0.80s; }
.puertas-grid .puerta:nth-child(10) { animation-delay: 0.90s; }
.puertas-grid .puerta:nth-child(11) { animation-delay: 1.00s; }
.puertas-grid .puerta:nth-child(12) { animation-delay: 1.10s; }
@keyframes reino-entrada {
    from { opacity: 0; transform: translateY(46px) scale(0.82); }
    to   { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes reino-flotar {
    0%, 100% { transform: translateY(0); }
    50%      { transform: translateY(-7px); }
}
@keyframes reino-vaiven {
    0%, 100% { transform: translateY(-6px) rotateY(0deg) scale(1); }
    50%      { transform: translateY(-6px) rotateY(10deg) scale(1.03); }
}
@keyframes reino-brillo-oro-reposo {
    from { box-shadow: 0 0 8px 2px #FFD70022; }
    to   { box-shadow: 0 0 16px 5px #FFD70055; }
}
@keyframes reino-brillo-zafiro {
    from { box-shadow: 0 0 12px 3px #0F52BA66; }
    to   { box-shadow: 0 0 26px 8px #0F52BAcc; }
}
@keyframes reino-brillo-luz-viva {
    from { box-shadow: 0 0 20px 6px #ffffffaa; }
    to   { box-shadow: 0 0 44px 16px #ffffffff; }
}
.puerta-simbolo { font-size: 1.7rem; display: block; }
.puerta-nombre {
    font-size: 0.68rem; color: var(--color-oro-suave); letter-spacing: 0.5px;
    text-transform: uppercase; margin-top: 3px; display: block;
}
.puerta-abierta .puerta-nombre { color: #d7e8ff; }
.puerta-dorada .puerta-nombre { color: #0A2E63; }
.puerta-estado { font-size: 0.6rem; color: #8f84b3; display: block; margin-top: 1px; }
.puerta-abierta .puerta-estado { color: #bcdcff; }
.puerta-dorada .puerta-estado { color: #0A2E63; font-weight: 700; }

/* ---------------------------------------------------------------
   RESTAURA LA ESCRITURA SAGRADA - hermano mayor del boton zafiro
   del Circulo Sagrado: mismo cristal de luz, pero con un filo de
   oro que lo distingue como el paso que precede al sello (la
   oracion se recita ANTES de sellar). Pulso dorado propio, mas
   lento y solemne que el de las puertas.
   --------------------------------------------------------------- */
.restaura-escritura-btn {
    background: linear-gradient(135deg, #FFF9E6 0%, #F7FAFF 25%, #BFD7FF 55%, #0F52BA 100%) !important;
    color: #5B3A00 !important;
    font-weight: 800 !important;
    font-size: 1.05rem !important;
    letter-spacing: 0.5px;
    border: 1.5px solid var(--color-oro) !important;
    border-radius: 999px !important;
    padding: 0.9rem 1.6rem !important;
    box-shadow: 0 0 18px 3px #FFD70066, 0 0 40px 10px #ffffffaa inset !important;
    transition: box-shadow 0.3s ease, transform 0.15s ease;
    animation: restaura-pulso-oro 2.6s ease-in-out infinite alternate;
}
.restaura-escritura-btn:hover {
    box-shadow: 0 0 30px 8px #FFD700aa, 0 0 55px 14px #ffffffcc inset !important;
    transform: translateY(-1px);
}
@keyframes restaura-pulso-oro {
    from { box-shadow: 0 0 14px 2px #FFD70055, 0 0 34px 8px #ffffff99 inset; }
    to   { box-shadow: 0 0 26px 7px #FFD700aa, 0 0 48px 14px #ffffffcc inset; }
}

/* Texto de la oracion: dorado, sereno, en la misma familia serif
   que el titulo del Reino, con una entrada suave. */
.declaracion-dorada {
    color: var(--color-oro);
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 1.05rem;
    line-height: 1.8;
    text-align: center;
    text-shadow: 0 0 10px #FFD70066, 0 0 22px #FFD70033;
    white-space: pre-line;
    max-width: 46rem;
    margin: 1.2rem auto 0.5rem auto;
    padding: 1.2rem 1.5rem;
    background: radial-gradient(ellipse at 50% 0%, #FFD70014 0%, transparent 70%);
    border-top: 1px solid #FFD70044;
    border-bottom: 1px solid #FFD70044;
    animation: declaracion-entrada 1.4s ease-out backwards;
}
@keyframes declaracion-entrada {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ---------------------------------------------------------------
   AJUSTES FINALES (mandan sobre todo lo anterior):
     - Todas las letras -> #9A7125
     - Puertas (Reino de las 12 Puertas) -> #7A6789
     - Fondo de toda la app -> #00FFFF (cian de la imagen de referencia)
   --------------------------------------------------------------- */
* {
    color: #9A7125 !important;
}

html, body, gradio-app, .gradio-container, .dark, .gradio-container.dark {
    background: #00FFFF !important;
}

.puerta,
.puerta-cerrada,
.puerta-abierta,
.puerta-dorada {
    border-color: #7A6789 !important;
}

/* Reposo: version oscura del tono de puerta -- apagada */
.puerta-cerrada {
    background: linear-gradient(180deg, #3a3042 0%, #1c1620 100%) !important;
}

/* Abierta: version media, mas viva que la cerrada */
.puerta-abierta {
    background: linear-gradient(180deg, #5c4d6e 0%, #3a2f45 100%) !important;
}

/* Sellada: se enciende de verdad -- version clara/brillante del tono,
   para que siga notandose que la capa ha terminado */
.puerta-dorada {
    background: linear-gradient(180deg, #ffffff 0%, #d9cfe6 55%, #7A6789 100%) !important;
}

/* ---------------------------------------------------------------
   SELLO DE LA PUERTA -- animacion que se dispara cuando se Sella
   el Circulo (las 12 puertas pasan a "puerta-dorada" a la vez):
     1) Fogonazo de luz dorada brillante desde el centro
     2) Particulas doradas convergiendo hacia el medio de la puerta
     3) El nombre de la casa/tribu toma forma a partir de esas particulas
     4) Debajo aparece el mensaje: "El pacto para la casa X esta cumplido"
   Marcado ya insertado en reino_puertas.py (funcion render_puertas,
   rama "doradas"), dentro de cada puerta ya sellada:
     <div class="puerta-sello-capa">
       <div class="puerta-sello-flash"></div>
       <span class="puerta-sello-llama">🔥</span>
       <div class="puerta-sello-particulas">
         <span style="--dx:-34px;--dy:-18px"></span>
         <span style="--dx:30px;--dy:-22px"></span>
         <span style="--dx:-22px;--dy:26px"></span>
         <span style="--dx:26px;--dy:20px"></span>
         <span style="--dx:0px;--dy:-34px"></span>
         <span style="--dx:0px;--dy:32px"></span>
       </div>
       <span class="puerta-nombre-casa">{nombre_de_la_casa}</span>
       <span class="puerta-pacto-mensaje">El pacto para la casa {nombre_de_la_casa} esta cumplido</span>
     </div>
   --------------------------------------------------------------- */
.puerta-sello-capa {
    position: relative;
}

/* 1) Fogonazo dorado */
.puerta-sello-flash {
    position: absolute;
    inset: 0;
    border-radius: 12px 12px 5px 5px;
    background: radial-gradient(circle, #FFD700ff 0%, #FFD70000 70%);
    opacity: 0;
    pointer-events: none;
    animation: sello-flash 0.9s ease-out forwards;
}
@keyframes sello-flash {
    0%   { opacity: 0;   transform: scale(0.3); }
    35%  { opacity: 1;   transform: scale(1.15); }
    100% { opacity: 0;   transform: scale(2.2); }
}

/* 1b) Llama dorada -- aparece justo tras el fogonazo, antes de las
   particulas, para remarcar que la puerta "arde" en oro al sellarse */
.puerta-sello-llama {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%) scale(0.4);
    font-size: 1.6rem;
    opacity: 0;
    filter: drop-shadow(0 0 8px #FFD700cc);
    animation: sello-llama 0.8s ease-out forwards;
    animation-delay: 0.15s;
}
@keyframes sello-llama {
    0%   { opacity: 0; transform: translate(-50%, -50%) scale(0.3); }
    30%  { opacity: 1; transform: translate(-50%, -50%) scale(1.3); }
    70%  { opacity: 1; transform: translate(-50%, -55%) scale(1.05); }
    100% { opacity: 0; transform: translate(-50%, -75%) scale(0.7); }
}

/* 2) Particulas doradas convergiendo al centro */
.puerta-sello-particulas {
    position: absolute;
    inset: 0;
    pointer-events: none;
}
.puerta-sello-particulas span {
    position: absolute;
    top: 50%;
    left: 50%;
    width: 4px;
    height: 4px;
    border-radius: 50%;
    background: #FFD700;
    box-shadow: 0 0 6px 2px #FFD700cc;
    opacity: 0;
    animation: particula-converger 1.1s ease-in forwards;
}
/* Cada particula parte de un angulo/distancia distinta via --dx/--dy,
   fijados inline en el HTML (ver marcado de ejemplo arriba) */
@keyframes particula-converger {
    0%   { opacity: 1; transform: translate(calc(-50% + var(--dx)), calc(-50% + var(--dy))) scale(1); }
    100% { opacity: 0; transform: translate(-50%, -50%) scale(0.2); }
}

/* 3) El nombre de la casa "se forma" desde las particulas */
.puerta-nombre-casa {
    display: block;
    text-align: center;
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 0.95rem;
    letter-spacing: 0.4em;
    color: #FFD700;
    text-shadow: 0 0 12px #FFD700aa;
    opacity: 0;
    animation: nombre-casa-formarse 1s ease-out forwards;
    animation-delay: 0.9s;
}
@keyframes nombre-casa-formarse {
    0%   { opacity: 0; letter-spacing: 1.4em; filter: blur(6px); }
    100% { opacity: 1; letter-spacing: 0.05em; filter: blur(0); }
}

/* 4) Mensaje del pacto cumplido */
.puerta-pacto-mensaje {
    display: block;
    text-align: center;
    font-size: 0.65rem;
    font-style: italic;
    color: #9A7125;
    margin-top: 2px;
    opacity: 0;
    animation: pacto-mensaje-aparecer 0.8s ease-out forwards;
    animation-delay: 1.7s;
}
@keyframes pacto-mensaje-aparecer {
    from { opacity: 0; transform: translateY(4px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ---------------------------------------------------------------
   Puerta suelta por capa (usada en cada Accordion de app.py junto
   a su boton "Ejecutar"). Estos estilos vivian antes metidos a pelo
   en un gr.HTML dentro de app.py -- se trasladan aqui para que
   app.py no lleve ningun CSS propio.
   --------------------------------------------------------------- */
.puerta-capa-solo {
    max-width: 150px;
    margin: 0.5rem 0;
}
.puerta-capa-solo .puerta-simbolo { font-size: 1.6rem; display: block; }
.puerta-capa-solo .puerta-nombre { color: #e8dcff; display: block; font-weight: 600; }
.puerta-capa-solo .puerta-estado { color: #b7a9e0; font-size: 0.8rem; display: block; }
.puerta-trabajando {
    opacity: 0.9 !important;
    filter: none !important;
    border-color: #8ec9ff88 !important;
    animation: reino-entrada 0.8s ease-out backwards,
               reino-flotar 3.6s ease-in-out infinite,
               pc-pulso 0.9s ease-in-out infinite !important;
}
@keyframes pc-pulso {
    0%, 100% { box-shadow: 0 0 6px 1px #8ec9ff44; }
    50%      { box-shadow: 0 0 18px 5px #8ec9ffbb; }
}
"""

def apply_fenix_theme():
    """
    Returns a Gradio theme object.
    Here we simply use the built‑in Soft theme and let the CSS handle colours.
    """
    return gr.themes.Soft()

def fenix_header(title: str, subtitle: str):
    """
    Inserts a header block with the given title and subtitle.
    """
    with gr.Row():
        gr.Markdown(f"<h1>{title}</h1>")
        gr.Markdown(f"<p>{subtitle}</p>")

def fenix_footer():
    """
    Inserts a small footer with a link to the documentation.
    """
    with gr.Row():
        gr.Markdown(
            "<div class='fenix-footer'>"
            "© 2024 Tanakh Translator – "
            "<a href='https://github.com/your-repo/tanakh-translator' target='_blank'>Documentación</a>"
            "</div>"
        )