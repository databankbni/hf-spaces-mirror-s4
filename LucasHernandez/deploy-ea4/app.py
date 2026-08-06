import gradio as gr
import joblib
import numpy as np

# Modelo de Regresión (MatchKills)
modelo_rf = joblib.load("modelo_rf.pkl")
features_reg_disponibles = joblib.load("features.pkl")

# Modelo de Clasificación (Survived)
modelo_clf = joblib.load("modelo_clf.pkl")
features_clf_disponibles = joblib.load("features_clf.pkl")


def predecir_regresion(*args):
    caracteristicas = np.array([args])
    prediccion = modelo_rf.predict(caracteristicas)
    return f"Match Kills Estimados: {prediccion[0]:.2f}"


def predecir_clasificacion(*args):
    caracteristicas = np.array([args])
    prediccion = modelo_clf.predict(caracteristicas)[0]
    if hasattr(modelo_clf, "predict_proba"):
        probabilidad = modelo_clf.predict_proba(caracteristicas)[0][1]
        etiqueta = "Sobrevive" if prediccion == 1 else "No sobrevive"
        return f"{etiqueta} (probabilidad de sobrevivir: {probabilidad:.2%})"
    etiqueta = "Sobrevive" if prediccion == 1 else "No sobrevive"
    return etiqueta


entradas_reg = [gr.Number(label=feat) for feat in features_reg_disponibles]
entradas_clf = [gr.Number(label=feat) for feat in features_clf_disponibles]

tab_regresion = gr.Interface(
    fn=predecir_regresion,
    inputs=entradas_reg,
    outputs="text",
    title="Predicción de MatchKills",
    description="Estima el total acumulado de kills del jugador en la partida."
)

tab_clasificacion = gr.Interface(
    fn=predecir_clasificacion,
    inputs=entradas_clf,
    outputs="text",
    title="Predicción de Supervivencia",
    description="Predice si el jugador sobrevivirá la ronda actual."
)

interfaz = gr.TabbedInterface(
    [tab_regresion, tab_clasificacion],
    tab_names=["Regresión: MatchKills", "Clasificación: Survived"]
)

interfaz.launch()
