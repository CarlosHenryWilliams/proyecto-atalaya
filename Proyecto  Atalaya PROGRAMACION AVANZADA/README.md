# Monitor de sitios web - ATALAYA
## Franco Martinez Fosco - Carlos Henry Williams

Revisa cada pocos segundos el estado y el tiempo de respuesta de muchos sitios y avisa por Telegram cuando uno se cae o se recupera.

## Cómo ejecutarlo

```
Se debera tener python instalado  y continuar con los siguientes pasos:
1- python -m pip install -r requirements.txt
pip install -r requirements.txt

2- Ejecucion se necesitaran 2 terminales (POWERSHELL O TERMINAL DE VISUAL STUDIO).
python -m uvicorn sitios_demo:app --port 9000       # terminal 1: sitios de prueba  
python -m uvicorn app:app --port 8000   # terminal 2: monitor y panel (en Windows: set INTERVALO=3) (SIN TELEGRAM, CON TELEGRAM VER MAS ABAJO)
```
¿Como funciona? Seguir los siguientes pasos:

1. Abrir http://127.0.0.1:8000 y tocar "Cargar 50 de prueba".
2. Hacer que caiga un sitio abriendo http://127.0.0.1:9000/sitio/3/caer (con `/levantar` se recupera).
3. Medición: `python benchmark.py 50`.  
## Medicion lo que hace es ver cuantos segundos tardan en abrir x cantidad de siitos en este caso 50 


## Avisos (opcional)

Variables de entorno. Si no están, solo se imprime en consola.

- Telegram: crear un bot con @BotFather, sumarlo a un grupo con todo el equipo y definír `TELEGRAM_TOKEN` (lo envia el bot @BotFather una vez que se sumo al grupo el bot creado) y `TELEGRAM_CHAT_ID` (el id del grupo se ve en `https://api.telegram.org/botTOKEN/getUpdates  (reemplazar palabra TOKEN)` después de escribir en el grupo). 
En la terminal que  corre el puerto 8000

Ejecutar de la siguiente forma
$env:TELEGRAM_TOKEN="TOKEN"
$env:TELEGRAM_CHAT_ID="ID DEL GRUPO"
$env:INTERVALO=3
python -m uvicorn app:app --port 8000

-----------------------