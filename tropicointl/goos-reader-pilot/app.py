"""GOOS Reader Pilot — interface.

Esta camada e deliberadamente fina. Ela nao contem regra de negocio: valida
entrada, chama o nucleo (`core/`) e formata saida.

O nucleo e o mesmo que a PWA comercial vai consumir. Trocar o Gradio por
FastAPI + PWA no futuro nao toca em nenhum arquivo de `core/`.
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from pathlib import Path

import gradio as gr

from core import audio as audio_mod
from core import retention, voices
from core.config import (AUDIO_DIR, CHUNK_MAX_CHARS, DATA_DIR, MAX_CHARS,
                         MAX_UPLOAD_MB, RETENTION_HOURS, UPLOAD_DIR)
from core.pdf_extract import PDFError, extract_with_report
from core.text_clean import chunk_text, clean_pages, contar_pausas_internas
from core.tts import TTSError, get_engine

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)-7s %(name)s  %(message)s",
                    datefmt="%H:%M:%S")
log = logging.getLogger("goos.pilot")


# ------------------------------------------------------------------ etapa 1

def ler_pdf(arquivo):
    """Extrai e limpa o texto. Nao sintetiza nada.

    Esta etapa e separada da geracao de proposito: o usuario ve exatamente o
    que a voz vai ler ANTES de gastar minutos de processamento. Se o texto
    estiver sujo, o audio sairia sujo — e melhor descobrir aqui.
    """
    if arquivo is None:
        return "", gr.update(interactive=False), "Escolha um arquivo PDF."

    caminho = Path(arquivo)
    if caminho.suffix.lower() != ".pdf":
        return "", gr.update(interactive=False), "❌ O arquivo precisa ser um PDF."

    tam_mb = caminho.stat().st_size / 1048576
    if tam_mb > MAX_UPLOAD_MB:
        return "", gr.update(interactive=False), (
            f"❌ O arquivo tem {tam_mb:.1f} MB e o limite do piloto e {MAX_UPLOAD_MB} MB.")

    try:
        paginas, relatorio = extract_with_report(caminho.read_bytes())
    except PDFError as e:
        return "", gr.update(interactive=False), f"❌ {e}"
    except Exception as e:
        log.exception("Falha ao ler o PDF")
        return "", gr.update(interactive=False), f"❌ Nao consegui ler este PDF: {e}"

    texto = clean_pages(paginas)
    if not texto.strip():
        return "", gr.update(interactive=False), "❌ Nada de util sobrou apos a limpeza."
    if len(texto) > MAX_CHARS:
        return texto[:5000] + "\n\n[...cortado para exibicao...]", gr.update(interactive=False), (
            f"❌ O texto tem {len(texto):,} caracteres e o limite do piloto e "
            f"{MAX_CHARS:,}. Envie um trecho menor.".replace(",", "."))

    blocos = len(chunk_text(texto, CHUNK_MAX_CHARS))
    est = len(texto) / 12.6 / 60      # ~12,6 caracteres/s de fala

    aviso = ""
    if relatorio["imagens_com_possivel_texto"]:
        n = relatorio["imagens_com_possivel_texto"]
        aviso = (f"\n\n⚠️ Este PDF tem **{n} imagem(ns)** grande(s) o bastante para "
                 f"conter texto. Se algum título ou trecho for uma figura, ele **não "
                 f"será lido** — não há OCR nesta fase. Confira o texto abaixo; se "
                 f"faltar algo, você pode digitar direto na caixa.")

    return texto, gr.update(interactive=True), (
        f"✅ **{len(paginas)} pagina(s)** · **{len(texto):,} caracteres** · "
        f"{blocos} blocos · audio estimado em ~{est:.0f} min.\n\n"
        f"Confira o texto abaixo. **E exatamente isto que a voz vai ler.**"
        .replace(",", ".") + aviso)


# ------------------------------------------------------------------ etapa 2

def _nome_saida(arquivo, voz_id: str) -> str:
    base = Path(arquivo).stem if arquivo else "audio"
    base = re.sub(r"[^\w\s-]", "", base).strip()[:50] or "audio"
    return f"{base} - {voz_id}.mp3"


def gerar(arquivo, texto: str, voz_id: str, progress=gr.Progress()):
    """Sintetiza o texto ja exibido e devolve um unico MP3."""
    if not (texto or "").strip():
        raise gr.Error("Leia um PDF primeiro.")

    try:
        voz = voices.get(voz_id)
    except KeyError as e:
        raise gr.Error(str(e))

    blocos = chunk_text(texto, CHUNK_MAX_CHARS)
    if not blocos:
        raise gr.Error("Nao ha texto para ler.")

    engine = get_engine()
    t0 = time.time()
    partes = []

    progress(0, desc=f"Carregando a voz {voz_id}...")
    try:
        for i, (bloco, _fronteira) in enumerate(blocos):
            progress((i + 1) / len(blocos),
                     desc=f"Gerando com a voz {voz_id} — bloco {i + 1} de {len(blocos)}")
            bruto = engine.synth(bloco, voz)
            # Aparar o rastro do Kokoro e esticar as virgulas ANTES de emendar:
            # so assim o intervalo de fronteira e exato, e nao somado por cima
            # de um rastro variavel.
            bruto = audio_mod.aparar(bruto)
            partes.append(audio_mod.esticar_pausas(bruto, contar_pausas_internas(bloco)))
    except TTSError as e:
        raise gr.Error(str(e))
    except Exception as e:
        log.exception("Falha inesperada na sintese")
        raise gr.Error(f"Erro inesperado na geracao: {e}")

    final = audio_mod.join_chunks(partes, [f for _t, f in blocos])
    if final.size == 0:
        raise gr.Error("A sintese nao produziu audio.")

    destino = AUDIO_DIR / f"{uuid.uuid4().hex[:10]}_{_nome_saida(arquivo, voz_id)}"
    tam = audio_mod.to_mp3(final, destino)
    dur = audio_mod.duration_s(final)
    gasto = time.time() - t0

    log.info("Gerado: %s | %.1fs de audio | %d KB | %.0fs de processamento",
             destino.name, dur, tam // 1024, gasto)

    return str(destino), (
        f"✅ **Pronto.** Voz **{voz_id}** (Kokoro real) · "
        f"{int(dur // 60)} min {int(dur % 60):02d} s de audio · {tam / 1048576:.1f} MB · "
        f"gerado em {gasto:.0f}s.\n\n"
        f"Toque abaixo para ouvir, ou use o icone de download do player para "
        f"baixar o MP3.")


# ------------------------------------------------------------------ interface

CSS = """
.gradio-container { max-width: 820px !important; }
footer { display: none !important; }
"""

with gr.Blocks(title="GOOS Reader Pilot") as demo:

    gr.Markdown(
        "# GOOS Reader Pilot\n"
        "Transforma PDF em áudio para estudo. Voz gerada por **Kokoro-82M**, "
        "rodando neste servidor.\n\n"
        f"⚠️ **Piloto de validação.** Sem login e sem histórico. "
        f"PDFs e áudios são **apagados automaticamente após {RETENTION_HOURS:.0f} horas**. "
        f"Não envie material confidencial."
    )

    with gr.Row():
        with gr.Column(scale=1):
            arquivo = gr.File(label="1. Envie o PDF", file_types=[".pdf"], type="filepath")
            voz = gr.Radio(choices=voices.labels(), value=voices.DEFAULT_VOICE,
                           label="2. Escolha a voz")
            btn_ler = gr.Button("3. Ler PDF", variant="secondary")
            btn_gerar = gr.Button("4. Gerar áudio", variant="primary", interactive=False)

        with gr.Column(scale=1):
            status = gr.Markdown("Envie um PDF e clique em **Ler PDF**.")
            # O player do Gradio 6 ja traz o botao de download embutido.
            saida = gr.Audio(label="Áudio gerado", type="filepath", interactive=False)

    texto = gr.Textbox(label="Texto extraído — é isto que a voz vai ler",
                       lines=14, max_lines=24, interactive=True,
                       placeholder="O texto do PDF aparece aqui depois de "
                                   "clicar em 'Ler PDF'. Você pode editá-lo "
                                   "antes de gerar o áudio.")

    gr.Markdown(
        "---\n"
        "**Como testar:** envie o PDF → clique em **Ler PDF** → confira o texto → "
        "escolha a voz → clique em **Gerar áudio**.\n\n"
        "A geração leva mais ou menos o mesmo tempo que a duração do áudio. "
        "Um PDF que vira 10 minutos de áudio leva perto de 10 minutos. "
        "Mantenha a aba aberta."
    )

    # A leitura reabilita o botao de gerar; trocar de arquivo o desabilita de novo,
    # para impedir que o usuario gere audio de um PDF que ele nao conferiu.
    btn_ler.click(ler_pdf, inputs=[arquivo], outputs=[texto, btn_gerar, status])
    arquivo.change(lambda: (gr.update(interactive=False), "Clique em **Ler PDF**."),
                   outputs=[btn_gerar, status])
    btn_gerar.click(gerar, inputs=[arquivo, texto, voz], outputs=[saida, status])


if __name__ == "__main__":
    retention.start()

    # Aquece o modelo na subida. Sem isto, o primeiro usuario esperaria o
    # download de ~350 MB sem qualquer indicacao do que esta acontecendo.
    try:
        log.info("Aquecendo o motor Kokoro...")
        get_engine().warmup()
        log.info("Motor pronto.")
    except Exception:
        # Nao derruba a aplicacao: a interface sobe e o erro real aparece ao
        # usuario na primeira geracao, com mensagem util.
        log.exception("O motor NAO aqueceu. A primeira geracao vai falhar.")

    # concurrency_limit=1: a sintese e limitada por CPU e o Kokoro nao e
    # concorrente. Dois pedidos simultaneos nao terminariam mais rapido —
    # apenas competiriam pelo mesmo recurso e dobrariam o uso de memoria.
    demo.queue(max_size=8, default_concurrency_limit=1).launch(
        server_name="0.0.0.0",
        server_port=7860,
        allowed_paths=[str(DATA_DIR)],   # sem isto o Gradio recusa servir o MP3
        css=CSS,
        theme=gr.themes.Soft(),
    )
