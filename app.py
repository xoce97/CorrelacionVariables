from fastapi import FastAPI, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
import math
import json
import sqlite3
import os
from datetime import datetime

# Crear directorio de templates si no existe
os.makedirs("templates", exist_ok=True)

app = FastAPI(title="Calculadora Coeficiente de Pearson")
templates = Jinja2Templates(directory="templates")

# Inicializar base de datos
def init_db():
    conn = sqlite3.connect('correlation_history.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS correlation_calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            variable1_name TEXT NOT NULL,
            variable2_name TEXT NOT NULL,
            values1 TEXT NOT NULL,
            values2 TEXT NOT NULL,
            correlation_coefficient REAL NOT NULL,
            interpretation TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Inicializar la base de datos al iniciar
init_db()

def calculate_pearson_correlation(x: list, y: list) -> float:
    """Calcula el coeficiente de correlación de Pearson"""
    n = len(x)
    
    if n != len(y):
        raise ValueError("Las listas deben tener la misma longitud")
    
    mean_x = sum(x) / n
    mean_y = sum(y) / n
    
    covariance = sum((xi - mean_x) * (yi - mean_y) for xi, yi in zip(x, y))
    variance_x = sum((xi - mean_x) ** 2 for xi in x)
    variance_y = sum((yi - mean_y) ** 2 for yi in y)
    
    if variance_x == 0 or variance_y == 0:
        return 0.0
    
    correlation = covariance / math.sqrt(variance_x * variance_y)
    return correlation

def interpret_correlation(r: float) -> dict:
    """Interpreta el coeficiente de correlación"""
    r_abs = abs(r)
    
    if r_abs >= 0.9:
        strength = "muy fuerte"
    elif r_abs >= 0.7:
        strength = "fuerte"
    elif r_abs >= 0.5:
        strength = "moderada"
    elif r_abs >= 0.3:
        strength = "débil"
    else:
        strength = "muy débil o inexistente"
    
    if r > 0:
        direction = "positiva"
        direction_desc = "Cuando una variable aumenta, la otra también tiende a aumentar"
    elif r < 0:
        direction = "negativa"
        direction_desc = "Cuando una variable aumenta, la otra tiende a disminuir"
    else:
        direction = "sin relación"
        direction_desc = "No hay relación lineal aparente entre las variables"
    
    return {
        "strength": strength,
        "direction": direction,
        "description": f"Correlación {direction} {strength}",
        "full_interpretation": f"{direction_desc}. La correlación es {strength} (r = {r:.4f})"
    }

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/calculate")
async def calculate_correlation(
    variable1: str = Form(...),
    variable2: str = Form(...),
    values1: str = Form(...),
    values2: str = Form(...)
):
    try:
        # Convertir strings a listas de números
        values1_list = [float(x.strip()) for x in values1.split(",") if x.strip()]
        values2_list = [float(x.strip()) for x in values2.split(",") if x.strip()]
        
        # Validaciones
        if not values1_list or not values2_list:
            return JSONResponse(
                status_code=400,
                content={"error": "Debe ingresar valores para ambas variables"}
            )
        
        if len(values1_list) != len(values2_list):
            return JSONResponse(
                status_code=400, 
                content={"error": f"Las variables deben tener la misma cantidad de valores. Variable 1: {len(values1_list)}, Variable 2: {len(values2_list)}"}
            )
        
        if len(values1_list) < 2:
            return JSONResponse(
                status_code=400,
                content={"error": "Se necesitan al menos 2 valores para calcular la correlación"}
            )
        
        # Calcular coeficiente de Pearson
        correlation_coefficient = calculate_pearson_correlation(values1_list, values2_list)
        
        # Interpretación
        interpretation = interpret_correlation(correlation_coefficient)
        
        # Guardar en base de datos
        conn = sqlite3.connect('correlation_history.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO correlation_calculations 
            (variable1_name, variable2_name, values1, values2, correlation_coefficient, interpretation)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            variable1, 
            variable2, 
            json.dumps(values1_list), 
            json.dumps(values2_list),
            float(correlation_coefficient),
            interpretation["full_interpretation"]
        ))
        conn.commit()
        calculation_id = cursor.lastrowid
        conn.close()
        
        return {
            "variable1": variable1,
            "variable2": variable2,
            "values1": values1_list,
            "values2": values2_list,
            "correlation": round(correlation_coefficient, 4),
            "interpretation": interpretation,
            "calculation_id": calculation_id
        }
        
    except ValueError as e:
        return JSONResponse(
            status_code=400,
            content={"error": "Los valores deben ser números válidos separados por comas"}
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Error interno: {str(e)}"}
        )

@app.get("/history")
async def get_history():
    try:
        conn = sqlite3.connect('correlation_history.db')
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, variable1_name, variable2_name, correlation_coefficient, 
                   interpretation, created_at
            FROM correlation_calculations 
            ORDER BY created_at DESC 
            LIMIT 20
        ''')
        
        calculations = cursor.fetchall()
        conn.close()
        
        history = []
        for calc in calculations:
            history.append({
                "id": calc[0],
                "variable1": calc[1],
                "variable2": calc[2],
                "correlation": round(calc[3], 4),
                "interpretation": calc[4],
                "created_at": calc[5]
            })
        
        return {"history": history}
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={"error": f"Error al cargar historial: {str(e)}"}
        )

@app.get("/health")
async def health_check():
    return {"status": "ok", "message": "Calculadora de Pearson funcionando"}

if __name__ == "__main__":
    import uvicorn
    print("🚀 Iniciando Calculadora de Correlación de Pearson...")
    print("📊 Accede en: http://localhost:8000")
    print("⏹️  Presiona Ctrl+C para detener el servidor")
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)