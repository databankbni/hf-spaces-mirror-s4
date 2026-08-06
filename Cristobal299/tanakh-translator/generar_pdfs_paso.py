# -*- coding: utf-8 -*-
"""
generar_pdfs_paso.py — Puerta 11 (Benjamín), el ÚNICO paso final del
Círculo: genera los PDFs de los 39 libros y arma el ZIP, usando lo que
ya expone generar_pdfs_tanaj.py (lo mismo que la Capa 21 manual).

Se ejecuta como CUALQUIER otro paso del Círculo: si el runner lo vuelve
a llamar porque "aún queda trabajo", esta vez consulta el estado en vez
de reiniciar la generación desde cero (usa un archivo-marca local para
saber si ya arrancó).

⚠️ NOTA para Cristóbal: armé esto mirando cómo lo llama app.py
(iniciar_generacion_pdfs(supabase, libro), consultar_estado_pdf(),
obtener_zip_disponible()), pero no tengo a la vista el código de
generar_pdfs_tanaj.py. Si alguna firma no calza exacto, decímelo y lo
ajusto — la idea general (arrancar una vez, después solo consultar
estado hasta que el ZIP esté listo) debería seguir sirviendo igual.
"""
import os
from pathlib import Path

from generar_pdfs_tanaj import (
    iniciar_generacion_pdfs,
    consultar_estado_pdf,
    obtener_zip_disponible,
)
from supabase import create_client

BASE_DIR = Path(__file__).parent
_MARCA = BASE_DIR / ".pdfs_iniciado"

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        print("--- ERROR --- Falta SUPABASE_URL/SUPABASE_KEY en el entorno.")
        return

    supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

    if not _MARCA.exists():
        print(iniciar_generacion_pdfs(supabase, ""))  # "" = los 39 libros
        try:
            _MARCA.write_text("iniciado", encoding="utf-8")
        except Exception:
            pass
        print("\npendiente: generación de PDFs recién iniciada.")
        return

    estado = consultar_estado_pdf()
    print(estado)
    zip_path = obtener_zip_disponible()
    if zip_path:
        print(f"\ncompletado: ZIP listo en {zip_path}")
        try:
            _MARCA.unlink()
        except Exception:
            pass
    else:
        print("\npendiente: todavía generando los PDFs.")


if __name__ == "__main__":
    main()
