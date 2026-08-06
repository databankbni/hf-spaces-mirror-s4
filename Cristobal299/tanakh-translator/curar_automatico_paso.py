# -*- coding: utf-8 -*-
"""
curar_automatico_paso.py — Envoltorio de una sola pieza para que el
curado automático de la Capa 13 (curar_experto.curar_automatico) sea un
PASO más del Círculo, ejecutado como script — igual que todos los
demás — en vez de ser una función en memoria.

Lo único que hace es llamar a curar_experto.curar_automatico() (solo
Experto, determinista, SIN IA) e imprimir el resultado con las mismas
palabras que el Círculo ya sabe leer:
  - si quedan Strong sin ficha en el experto -> imprime "pendiente(s)"
    para que el Círculo lo repita más tarde si hace falta,
  - si no queda ninguno -> imprime "completado".

Se usa dos veces en el Círculo: una en la Capa 13 (curado en sí) y otra
en la vuelta de confirmación (después de repetir 7,8,9,11), donde solo
confirma que ya no quedan huecos.
"""
import curar_experto as CE


def main():
    try:
        informe, pendientes = CE.curar_automatico()
    except Exception as e:  # pragma: no cover
        print(f"--- ERROR --- No pude correr el curado automático: {e}")
        return
    print(informe)
    if pendientes:
        print(f"\npendientes: quedan {len(pendientes)} Strong sin ficha en el experto.")
    else:
        print("\ncompletado: sin pendientes, el experto cubrió todos los huecos reales.")


if __name__ == "__main__":
    main()
