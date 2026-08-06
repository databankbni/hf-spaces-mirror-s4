"""Extracao de texto de PDF (nucleo reaproveitavel).

Responsabilidade unica: transformar bytes de PDF em texto bruto por pagina.
Nao limpa, nao segmenta, nao decide nada sobre o conteudo.
"""
from __future__ import annotations

import fitz  # PyMuPDF


class PDFError(Exception):
    """Erro de extracao com mensagem destinada ao usuario final."""


def extract_pages(data: bytes) -> list[str]:
    """Devolve o texto de cada pagina do PDF, na ordem.

    Levanta PDFError com mensagem em portugues clara para os casos que o
    usuario pode resolver sozinho: arquivo invalido, protegido por senha,
    ou digitalizado (imagem sem camada de texto).
    """
    return _abrir(data)[0]


def extract_with_report(data: bytes) -> tuple[list[str], dict]:
    """Como `extract_pages`, mas tambem relata o que NAO pode ser lido.

    Existe por causa de um caso real: um PDF com o corpo em texto e os
    titulos de capitulo em imagem. A verificacao de "PDF digitalizado" so
    recusa arquivos com ZERO texto — um hibrido como esse passa e perde os
    titulos em silencio. Perda silenciosa e pior que recurso ausente: o
    usuario nao tem como saber que faltou alguma coisa.

    Este relatorio nao faz OCR. Ele apenas conta imagens grandes o bastante
    para conter texto legivel, para que a interface possa avisar.
    """
    pages, doc_imgs = _abrir(data)
    return pages, {"paginas": len(pages), "imagens_com_possivel_texto": doc_imgs}


def _abrir(data: bytes) -> tuple[list[str], int]:
    try:
        doc = fitz.open(stream=data, filetype="pdf")
    except Exception:
        raise PDFError("Nao foi possivel abrir o arquivo. Ele e mesmo um PDF valido?")

    with doc:
        if doc.needs_pass:
            raise PDFError("Este PDF esta protegido por senha. Remova a protecao e envie de novo.")
        if doc.page_count == 0:
            raise PDFError("Este PDF nao tem paginas.")

        pages: list[str] = []
        imgs = 0
        for page in doc:
            pages.append(page.get_text("text") or "")
            # Uma imagem menor que ~40x15 pt e ornamento, nao texto.
            for im in page.get_image_info():
                b = im["bbox"]
                if (b[2] - b[0]) >= 40 and (b[3] - b[1]) >= 15:
                    imgs += 1

    if not any(p.strip() for p in pages):
        raise PDFError(
            "Este PDF nao contem texto selecionavel — provavelmente e um documento "
            "digitalizado (imagem). O GOOS Reader ainda nao faz reconhecimento optico (OCR)."
        )
    return pages, imgs
