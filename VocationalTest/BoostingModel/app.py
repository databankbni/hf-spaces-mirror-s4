import gradio as gr
import json
import joblib
import pandas as pd
import numpy as np
from pymongo import MongoClient, errors as pymongo_errors
from datetime import datetime
import os
import matplotlib.pyplot as plt

# --- CONFIGURACIÓN DE RUTAS Y CONSTANTES ---
lang="en"
DEPLOY_FOLDER = "" 
# --- Configuración de MongoDB ---
MONGO_URI_ENV = os.getenv("MONGO_URI")
MONGO_URI_FALLBACK = "mongodb+srv://saulazyu:MongoDB@cluster0.eakmhvq.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"
MONGO_URI = MONGO_URI_ENV if MONGO_URI_ENV else MONGO_URI_FALLBACK
DB_NAME = "CHASIDE_TEST"
COLLECTION_NAME = "Students_Data_XGBoost" 

# --- Variables Globales ---
mongo_client, db_mongo, collection_mongo = None, None, None
questions_data, personalidades_data = [], {}
final_model, encoders = None, None

# Mapas estáticos para cálculo de puntajes
intereses_map = {
    "C": [1, 12, 20, 53, 64, 71, 78, 85, 91, 98], "H": [9, 25, 34, 41, 56, 67, 74, 80, 89, 95],
    "A": [3, 11, 21, 28, 36, 45, 50, 57, 81, 96], "S": [8, 16, 23, 33, 44, 52, 62, 70, 87, 92],
    "I": [6, 19, 27, 38, 47, 54, 60, 75, 83, 97], "D": [5, 14, 24, 31, 37, 48, 58, 65, 73, 84],
    "E": [17, 32, 35, 42, 49, 61, 68, 77, 88, 93]
}
aptitudes_map = {
    "C": [2, 15, 46, 51], "H": [30, 63, 72, 86], "A": [22, 39, 76, 82],
    "S": [4, 29, 40, 69], "I": [10, 26, 59, 90], "D": [13, 18, 43, 66],
    "E": [7, 55, 79, 94]
}

AREA_NAME_TO_CODE = {
    "Administrativas y Contables": "C",
    "Humanísticas y Ciencias Sociales": "H",
    "Humanisticas y Ciencias Sociales": "H",
    "Artísticas": "A",
    "Artisticas": "A",
    "Medicina y Ciencias de la Salud": "S",
    "Ingeniería y Computación": "I",
    "Ingenieria y Computacion": "I",
    "Defensa y Seguridad": "D",
    "Ciencias Exactas y Agrarias": "E"
}

# --- Funciones de Carga e Inicialización ---
def connect_to_mongodb():
    global mongo_client, db_mongo, collection_mongo
    if not MONGO_URI: return False
    try:
        mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        mongo_client.admin.command('ping')
        print("Conexion a MongoDB establecida.")
        db_mongo = mongo_client[DB_NAME]
        collection_mongo = db_mongo[COLLECTION_NAME]
        return True
    except Exception as e:
        print(f"Error de conexion a MongoDB: {e}")
        return False

def load_data_files():
    global questions_data, personalidades_data, final_model, encoders
    # base_path = DEPLOY_FOLDER
    try:
        # Usamos QuestionEnglish.json según el archivo que me adjuntaste en turnos anteriores
        questions_path = os.path.join(DEPLOY_FOLDER, 'QuestionEnglish.json')
        personalidades_path = os.path.join(DEPLOY_FOLDER, 'personalidades.json')
        model_path = os.path.join(DEPLOY_FOLDER, 'final_model.joblib')
        encoders_path = os.path.join(DEPLOY_FOLDER, 'encoders.joblib')

        with open(questions_path, 'r', encoding='utf-8') as f:
            questions_data = json.load(f)
        with open(personalidades_path, 'r', encoding='utf-8') as f:
            personalidades_data = json.load(f)
        
        final_model = joblib.load(model_path)
        encoders = joblib.load(encoders_path)
        
        print("Todos los archivos de datos, modelo y codificadores cargados exitosamente.")
        return True
    except Exception as e:
        print(f"Error fatal durante la carga de archivos: {e}")
        return False

def calcular_deltas(scores_series):
    scores_ord = sorted(scores_series.values, reverse=True)
    # Agregamos una verificación para evitar errores si hay menos de 3 puntajes
    if len(scores_ord) < 3:
        delta1 = scores_ord[0] - scores_ord[1] if len(scores_ord) > 1 else 0
        delta2 = 0
        return delta1, delta2
    return scores_ord[0] - scores_ord[1], scores_ord[1] - scores_ord[2]

# --- Lógica de Predicción y Visualización ---

# --- ¡¡¡FUNCIÓN CORREGIDA Y SIMPLIFICADA!!! ---
def predict_vocational_profile(answers_dict):
    """
    Toma las respuestas del usuario, realiza la ingeniería de características
    y devuelve las predicciones del modelo.
    """
    if final_model is None or encoders is None:
        return ["Error: El modelo no está cargado."] * 4

    # 1. Crear DataFrame con las respuestas del usuario (1 fila, 98 columnas 'pX')
    # Esta es la fuente de verdad de las respuestas del usuario.
    respuestas_ordenadas = [1 if answers_dict.get(i, "No") == "Yes" else 0 for i in range(1, 99)]
    df_respuestas = pd.DataFrame([respuestas_ordenadas], columns=[f'p{i}' for i in range(1, 99)])

    # 2. Calcular puntajes a partir de df_respuestas
    df_scores_interes = pd.DataFrame()
    for area, preg_nums in intereses_map.items():
        cols = [f'p{num}' for num in preg_nums]
        df_scores_interes[f'pi_{area}'] = df_respuestas[cols].sum(axis=1)

    df_scores_aptitud = pd.DataFrame()
    for area, preg_nums in aptitudes_map.items():
        cols = [f'p{num}' for num in preg_nums]
        df_scores_aptitud[f'pa_{area}'] = df_respuestas[cols].sum(axis=1)

    # 3. Calcular deltas a partir de los puntajes obtenidos
    # .iloc[0] para obtener la Serie de la única fila
    delta_i_1, delta_i_2 = calcular_deltas(df_scores_interes.iloc[0])
    delta_a_1, delta_a_2 = calcular_deltas(df_scores_aptitud.iloc[0])

    # 4. Construir el vector de características FINAL (102 features) para el modelo
    X_pred = pd.concat([
        df_respuestas,
        pd.DataFrame({'delta_interes_1_2': [delta_i_1], 'delta_interes_2_3': [delta_i_2]}),
        pd.DataFrame({'delta_aptitud_1_2': [delta_a_1], 'delta_aptitud_2_3': [delta_a_2]})
    ], axis=1)

    # 5. Predecir y decodificar
    pred_cod = final_model.predict(X_pred).astype(int)
    predicted_profiles = []
    target_cols = ['perfil_interes_1_nombre', 'perfil_interes_2_nombre', 'perfil_aptitud_1_nombre', 'perfil_aptitud_2_nombre']
    for i, col_name in enumerate(target_cols):
        predicted_profiles.append(encoders[col_name].inverse_transform(pred_cod[:, i])[0])

    return predicted_profiles
# --- FIN DE LA FUNCIÓN CORREGIDA ---

def get_area_description(area_name, tipo_mapa):
    area_code = AREA_NAME_TO_CODE.get(area_name, area_name)

    for item in personalidades_data.get(tipo_mapa, []):
        if item.get("area") == area_code:
            return f"**{item['name']}**: {item.get('description', 'Description not available.')}"

    return f"Description for '{area_name}' was not found."

def save_prediction_to_mongodb(raw_answers, predicted_profiles):
    if collection_mongo is None: return False
    try:
        record = {
            "_id": f"pred_{datetime.now().strftime('%Y%m%d_%H%M%S%f')}", "fecha_hora": datetime.now(),
            "respuestas_raw": {str(k): v for k, v in raw_answers.items()},
            "perfiles_predichos": { "interes_1": predicted_profiles[0], "interes_2": predicted_profiles[1], "aptitud_1": predicted_profiles[2], "aptitud_2": predicted_profiles[3] }
        }
        collection_mongo.insert_one(record)
        return True
    except Exception as e:
        print(f"Error al guardar prediccion en MongoDB: {e}")
        return False

# --- Interfaz de Gradio ---
def create_gradio_app():
    if not all([questions_data, personalidades_data, final_model, encoders]):
        return gr.Markdown("# Error de Configuración de la Aplicación. Revisa los logs.")

    total_questions = len(questions_data)
    
    with gr.Blocks(theme=gr.themes.Base(primary_hue="orange", neutral_hue="slate")) as demo:
        current_q_index = gr.State(0)
        user_answers = gr.State({})

        with gr.Column(visible=True) as question_area:
            gr.Markdown("# AI-Assisted Vocational Guidance Tool ")
            gr.Markdown("Please answer each question with 'Yes' or 'No'. Think about whether the activity, profession, or attitude described feels like something that matches you.")
            progress_text = gr.Markdown(f"Question 1 of {total_questions}")
            initial_q_text = questions_data[0]['texto'] if total_questions > 0 else "No hay preguntas cargadas."
            question_text_md = gr.Markdown(f"### 1. {initial_q_text}")
            with gr.Row():
                btn_yes = gr.Button("Yes", variant="primary", scale=1)
                btn_no = gr.Button("No", variant="secondary", scale=1)
        
        with gr.Column(visible=False) as results_area:
            gr.Markdown("## Your Vocational Profile")
            gr.Markdown(
                "Based on your answers, these are the areas that best match your interests and aptitudes."
            )
            results_output_md = gr.Markdown("")
            storage_status_md = gr.Markdown("")
            gr.Markdown(
                "_Note: This tool is not the official CHASIDE test. It provides vocational guidance using a trained model based on CHASIDE-style response patterns._"  
                )
            btn_restart = gr.Button("Take the test again")

        def process_answer(choice, current_index, answers):
            q_id = questions_data[current_index]['id']
            answers[q_id] = choice
            next_index = current_index + 1

            if next_index < total_questions:
                next_q_text = f"### {next_index + 1}. {questions_data[next_index]['texto']}"
                prog_text = f"Question {next_index + 1} of {total_questions}"
                return {
                    current_q_index: next_index, user_answers: answers,
                    question_text_md: gr.Markdown(next_q_text), progress_text: gr.Markdown(prog_text),
                    question_area: gr.Column(visible=True), results_area: gr.Column(visible=False)
                }
            else:
                predicted_profiles = predict_vocational_profile(answers)
                
                output_str = "### Your strongest interest areas are:\n\n"
                output_str += get_area_description(predicted_profiles[0], "Interests") + "\n\n"
                output_str += get_area_description(predicted_profiles[1], "Interests") + "\n\n"
                
                output_str += "### Your strongest aptitude areas are:\n\n"
                output_str += get_area_description(predicted_profiles[2], "Aptitudes") + "\n\n"
                output_str += get_area_description(predicted_profiles[3], "Aptitudes") + "\n\n"

                save_success = save_prediction_to_mongodb(answers, predicted_profiles)
                status_msg = "Report completed. Thank you!" if save_success else ""

                return {
                    current_q_index: current_index, user_answers: answers,
                    question_area: gr.Column(visible=False), results_area: gr.Column(visible=True),
                    results_output_md: output_str, storage_status_md: gr.Markdown(status_msg)
                }

        def restart_test():
            initial_q_text = f"### 1. {questions_data[0]['texto']}"
            return {
                current_q_index: 0, user_answers: {},
                question_text_md: gr.Markdown(initial_q_text),
                progress_text: gr.Markdown(f"Question 1 of {total_questions}"),
                question_area: gr.Column(visible=True), results_area: gr.Column(visible=False),
                results_output_md: "", storage_status_md: ""
            }

        outputs_list = [ current_q_index, user_answers, question_text_md, progress_text, question_area, results_area, results_output_md, storage_status_md ]
        
        btn_yes.click(fn=process_answer, inputs=[gr.State("Yes"), current_q_index, user_answers], outputs=outputs_list)
        btn_no.click(fn=process_answer, inputs=[gr.State("No"), current_q_index, user_answers], outputs=outputs_list)
        btn_restart.click(fn=restart_test, inputs=None, outputs=outputs_list)
        
    return demo

# --- Bloque Principal de Ejecución ---
if __name__ == "__main__":
    print("Iniciando aplicacion de despliegue CHASIDE...")
    if load_data_files():
        connect_to_mongodb()
        app = create_gradio_app()
        app.launch()
        print("Aplicacion CHASIDE lanzada.")
    else:
        print("La aplicacion no pudo iniciar debido a errores de carga de archivos.")
