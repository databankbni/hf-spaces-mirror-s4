# -*- coding: utf-8 -*-
"""
lista2_strong.py (v4) — Ordena las colisiones por gravedad real.

Por cada palabra espanola que tapa 2+ Strong, muestra CUANTOS Strong
distintos la usan y el ingles (definition_en) de cada uno. Ordenado de
MAS Strong a menos: arriba salen los "cubos de basura" (una palabra
espanola pegada a decenas de Strong sin relacion, p.ej. 'bien'); abajo
quedan las de 2-3 Strong (donde estan los madre/codo, y tambien los
sinonimos legitimos que tu ojo descarta facil).

Usa solo dictionary_hebrew_spanish.json (translation_es + definition_en).
Uso (en ~/pdf-reader):   python lista2_strong.py
Salida: lista2_colisiones.txt
"""
import json, glob, os, re
from collections import defaultdict

ANALIZADO = "analizado"
DICT_ES   = "dictionary_hebrew_spanish.json"

def carga(p):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception as e:
        print(f"(aviso) no pude abrir {p}: {e}"); return {}

def campo(e, claves):
    if isinstance(e, dict):
        for k in claves:
            if e.get(k): return str(e[k]).strip()
    return None

def es_de(e): return campo(e, ("translation_es","translation","es"))
def en_de(e): return campo(e, ("definition_en","definition"))

def norm_es(g):
    g = g.lower().strip()
    g = re.split(r'\s+o\s+|,|/|;', g)[0].strip()
    g = re.sub(r'^(el|la|los|las|un|una|de|a)\s+','',g)
    return g

def main():
    des = carga(DICT_ES)
    if not des: print("No pude abrir el diccionario."); return

    mapa = defaultdict(lambda: defaultdict(lambda: {"n":0,"ej":None,"en":None}))
    for path in sorted(glob.glob(os.path.join(ANALIZADO,"*.json"))):
        libro = os.path.splitext(os.path.basename(path))[0]
        data = carga(path)
        for cap, versos in data.get("capitulos",{}).items():
            for v in versos:
                for pal in v.get("palabras",[]):
                    for s in (pal.get("s") or []):
                        clave=f"H{s}"; ent=des.get(clave)
                        g=es_de(ent)
                        if not g: continue
                        gn=norm_es(g)
                        if not gn: continue
                        e=mapa[gn][clave]; e["n"]+=1
                        if e["ej"] is None: e["ej"]=f"{libro} {cap}:{v.get('n')}"
                        if e["en"] is None: e["en"]=en_de(ent)

    col = {g:d for g,d in mapa.items() if len(d)>=2}
    # ordenar por nº de Strong distintos (desc), luego por apariciones
    orden = sorted(col.items(), key=lambda kv:(-len(kv[1]), -sum(x["n"] for x in kv[1].values())))

    cubos = [(g,d) for g,d in orden if len(d)>=5]
    pares = [(g,d) for g,d in orden if len(d)<5]

    out=[]
    out.append(f"COLISIONES ES↔Strong — {len(orden)} palabras espanolas tapan 2+ Strong")
    out.append(f"CUBOS DE BASURA (5+ Strong, glosa por defecto sospechosa): {len(cubos)}")
    out.append(f"Colisiones pequenas (2-4 Strong): {len(pares)}")
    out.append("="*70)
    out.append("\n########## CUBOS DE BASURA (revisar estos primero) ##########")
    for g,d in cubos:
        out.append(f"\n{g}   <- {len(d)} Strong distintos")
        for c,x in sorted(d.items(), key=lambda kv:-kv[1]['n']):
            out.append(f"    {c:7s} EN='{(x['en'] or '?')[:48]}'  ({x['n']}x) [{x['ej']}]")
    out.append("\n\n########## COLISIONES PEQUENAS (2-4 Strong) ##########")
    for g,d in pares:
        out.append(f"\n{g}   <- {len(d)} Strong")
        for c,x in sorted(d.items(), key=lambda kv:-kv[1]['n']):
            out.append(f"    {c:7s} EN='{(x['en'] or '?')[:48]}'  ({x['n']}x) [{x['ej']}]")
    open("lista2_colisiones.txt","w",encoding="utf-8").write("\n".join(out))

    print(f"OK -> lista2_colisiones.txt")
    print(f"Total colisiones: {len(orden)} | cubos de basura (5+ Strong): {len(cubos)}\n")
    print("TOP 20 CUBOS DE BASURA (palabra <- nº de Strong distintos):")
    for g,d in cubos[:20]:
        print(f"  {g:16s} <- {len(d)} Strong  ({sum(x['n'] for x in d.values())} apariciones)")

if __name__=="__main__":
    main()

