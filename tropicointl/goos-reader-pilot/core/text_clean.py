"""Limpeza e segmentacao do texto extraido do PDF.

Esta etapa e a que mais afeta a qualidade percebida do audio. Um PDF entrega
texto com quebras de linha no meio de frases, hifenizacao de fim de linha,
cabecalhos e rodapes repetidos e numeros de pagina soltos. Se isso chegar ao
sintetizador, o resultado e uma leitura entrecortada e cheia de ruido verbal.

Regra de conduta: esta etapa REMOVE e REUNE. Nunca reescreve o conteudo.
Nada e resumido, corrigido ou interpretado.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

# ---------------------------------------------------------------- padroes

# Numero de pagina isolado: "12", "- 12 -", "Pagina 12", "12 de 340"
_RE_PAGENUM = re.compile(
    r"^\s*(?:[-–—|]\s*)?(?:p[aá]g(?:ina)?\.?\s*)?\d{1,4}"
    r"(?:\s*(?:/|de)\s*\d{1,4})?\s*(?:[-–—|])?\s*$",
    re.IGNORECASE,
)

# Hifenizacao de fim de linha: "conhe-\ncimento" -> "conhecimento"
_RE_HYPHEN_BREAK = re.compile(r"(\w)[-\u00ad]\s*\n\s*(\w)")

# Quebra de linha simples = artefato de diagramacao do PDF, sempre vira espaco.
#
# Duas armadilhas, ambas encontradas em teste:
#   1. Nao se pode excluir quebras precedidas de pontuacao. "faz;\nele" e uma
#      frase unica cortada pela largura da pagina, nao duas frases.
#   2. E preciso exigir que a quebra NAO seja vizinha de outra quebra. Sem o
#      lookbehind (?<!\n), a segunda quebra de um "\n\n" satisfaz o padrao e o
#      paragrafo se dissolve.
_RE_SOFT_BREAK = re.compile(r"(?<!\n)\n(?!\n)")

_RE_MULTISPACE = re.compile(r"[ \t\u00a0]+")
_RE_MULTINEWLINE = re.compile(r"\n{3,}")

# Fim de sentenca: pontuacao final seguida de espaco e letra maiuscula/aspas.
# Protege abreviacoes comuns e numeracao ("art. 5", "Dr. Silva", "1.2").
_RE_SENT_SPLIT = re.compile(
    r"(?<=[.!?…])(?<!\b[A-Z]\.)(?<!\bDr\.)(?<!\bSr\.)(?<!\bSra\.)(?<!\bProf\.)"
    r"(?<!\bart\.)(?<!\bfig\.)(?<!\bpag\.)(?<!\betc\.)"
    r"\s+(?=[\"“'(\[]?[A-ZÁÀÂÃÉÊÍÓÔÕÚÇ0-9])"
)


# ---------------------------------------------------------------- limpeza

def _strip_controls(t: str) -> str:
    """Remove caracteres de controle e normaliza a forma Unicode."""
    t = unicodedata.normalize("NFKC", t)
    return "".join(c for c in t if c == "\n" or not unicodedata.category(c).startswith("C"))


_RE_DIGITOS = re.compile(r"\d+")

# Minimo de texto nao-numerico para que neutralizar digitos seja seguro.
_MIN_TEXTO_PARA_FUZZY = 20


def _assinatura(linha: str) -> str:
    return _RE_DIGITOS.sub("#", linha.strip())


def _chave(linha: str) -> str:
    """Chave de contagem de uma linha. Fuzzy se for longa, literal se for curta.

    Existe por causa de dois defeitos reais, em direcoes opostas.

    O primeiro: um cabecalho corrente carrega o numero da pagina DENTRO de si —
    "DOC 001 · Titulo · 09/07/2026 · 1", "... · 2", "... · 3". Contadas como
    texto literal, sao todas diferentes, nenhuma atinge o limiar de repeticao,
    e o cabecalho e lido em voz alta a cada pagina.

    O segundo, descoberto ao corrigir o primeiro: neutralizar digitos sem
    criterio faz "Capitulo 1" e "Capitulo 2" virarem a mesma chave — e os
    titulos de capitulo desaparecem. Trocar um defeito por outro pior.

    O criterio que separa os dois: quanto texto sobra quando os numeros saem.
    Um cabecalho corrente carrega uma frase inteira de identificacao. Um titulo
    curto nao. Abaixo de 20 caracteres uteis, so casamento exato — que e o
    comportamento conservador e nunca remove conteudo legitimo.
    """
    s = linha.strip()
    sem_numeros = _RE_DIGITOS.sub("", s).strip()
    return _assinatura(s) if len(sem_numeros) >= _MIN_TEXTO_PARA_FUZZY else s


def _repeated_lines(pages: list[str], min_pages: int = 3, ratio: float = 0.5) -> set[str]:
    """Chaves de cabecalhos e rodapes: linhas repetidas em muitas paginas.

    Um titulo corrente aparece em quase toda pagina. Uma frase do conteudo, nao.
    Exige-se um minimo de paginas para nao confundir repeticao legitima em
    documentos curtos.
    """
    if len(pages) < min_pages:
        return set()
    contagem = Counter()
    for p in pages:
        # Cabecalho/rodape vivem nas 3 primeiras e 3 ultimas linhas da pagina.
        linhas = [l.strip() for l in p.splitlines() if l.strip()]
        for l in linhas[:3] + linhas[-3:]:
            if 3 <= len(l) <= 90:
                contagem[_chave(l)] += 1
    limite = max(min_pages, int(len(pages) * ratio))
    return {k for k, n in contagem.items() if n >= limite}


def clean_pages(pages: list[str]) -> str:
    """Junta as paginas em um texto continuo e legivel em voz alta."""
    lixo = _repeated_lines(pages)
    limpas: list[str] = []

    for p in pages:
        linhas: list[str] = []
        for linha in p.splitlines():
            s = linha.strip()
            if not s:
                linhas.append("")
                continue
            if _chave(s) in lixo or _RE_PAGENUM.match(s):
                continue
            linhas.append(linha)
        limpas.append("\n".join(linhas))

    # Paginas sao unidas por quebra dupla: a ultima frase de uma pagina e a
    # primeira da seguinte quase nunca formam a mesma sentenca de forma segura.
    texto = "\n\n".join(limpas)

    texto = _strip_controls(texto)
    texto = _RE_HYPHEN_BREAK.sub(r"\1\2", texto)   # antes de juntar linhas
    texto = _RE_SOFT_BREAK.sub(" ", texto)         # junta linhas do paragrafo
    texto = _RE_MULTISPACE.sub(" ", texto)
    texto = _RE_MULTINEWLINE.sub("\n\n", texto)
    texto = "\n\n".join(b.strip() for b in texto.split("\n\n") if b.strip())
    return texto.strip()


# ---------------------------------------------------------------- segmentacao

def split_sentences(bloco: str) -> list[str]:
    return [s.strip() for s in _RE_SENT_SPLIT.split(bloco) if s.strip()]


def chunk_text(texto: str, max_chars: int) -> list[tuple[str, str]]:
    """Corta o texto em blocos de sintese: UMA FRASE POR BLOCO.

    Devolve (texto_do_bloco, fronteira_que_vem_depois), com fronteira em
    {"frase", "paragrafo", "corte", "fim"}.

    Uma frase por bloco nao e preferencia de estilo — e o que torna a cadencia
    controlavel. Tudo que sobra DENTRO de um bloco e virgula; tudo ENTRE blocos
    e fim de frase. Como o texto e nosso, sabemos qual e qual sem precisar
    adivinhar pelo audio.

    E por que nao cortar tambem nas virgulas, ja que daria controle total?
    Porque foi medido, e o Kokoro diferencia: antes de virgula o F0 sobe
    (+0.64 st, contorno de continuacao); antes de ponto cai (-1.89 st, contorno
    terminal). 2.53 st de diferenca. Cortar numa virgula sintetizaria a oracao
    isolada, que ganharia queda terminal no lugar da subida. A PAUSA do Kokoro e
    uniforme (~150ms em qualquer pontuacao); a MELODIA dele nao e. Estica-se a
    pausa no audio; nunca se parte a melodia.

    `fronteira == "corte"` marca a excecao: uma unica frase maior que o limite
    (lista sem pontuacao). Nao e fronteira linguistica — e emenda tecnica, e
    recebe o menor intervalo possivel.
    """
    blocos: list[tuple[str, str]] = []
    paragrafos = [p for p in texto.split("\n\n") if p.strip()]
    for ip, paragrafo in enumerate(paragrafos):
        ultimo_par = ip == len(paragrafos) - 1
        sents = [s for s in split_sentences(paragrafo) if s.strip()]
        for isent, sent in enumerate(sents):
            sent = sent.strip()
            while len(sent) > max_chars:
                corte = sent.rfind(" ", 0, max_chars)
                corte = corte if corte > max_chars // 2 else max_chars
                blocos.append((sent[:corte].strip(), "corte"))
                sent = sent[corte:].strip()
            if not sent:
                continue
            ultima = isent == len(sents) - 1
            blocos.append((sent, "paragrafo" if (ultima and not ultimo_par)
                           else "fim" if ultima else "frase"))
    if blocos:
        blocos[-1] = (blocos[-1][0], "fim")
    return blocos


def contar_pausas_internas(bloco: str) -> int:
    """Quantas pausas o Kokoro deve ter produzido DENTRO deste bloco.

    Conta a pontuacao que gerou pausa medida: virgula, ponto e virgula, dois
    pontos, travessao. O ponto final nao entra — ele fecha o bloco.

    Existe para achar essas pausas no audio pela CONTAGEM, e nao por limiar de
    duracao. Isso importa: na calibracao uma virgula recebeu apenas 70ms, dentro
    da faixa dos fechamentos de consoante oclusiva (40-50ms). Nenhum limiar
    separa os dois com seguranca. A contagem separa: os N maiores silencios
    internos sao as N pontuacoes, e as oclusivas ficam sempre abaixo.
    """
    return sum(bloco.count(c) for c in ",;:") + bloco.count(" — ") + bloco.count(" – ")
