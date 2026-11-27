import asyncio
import random

from fastapi import FastAPI, Response

app = FastAPI()
caidos: set[int] = set()


@app.get("/sitio/{n}")
async def sitio(n: int, resp: Response):
    await asyncio.sleep(random.uniform(0.1, 0.5))  # latencia simulada
    if n in caidos:
        resp.status_code = 503
        return {"sitio": n, "estado": "caído"}
    return {"sitio": n, "estado": "ok"}


@app.get("/sitio/{n}/caer")
def caer(n: int):
    caidos.add(n)
    return {"caído": n}


@app.get("/sitio/{n}/levantar")
def levantar(n: int):
    caidos.discard(n)
    return {"levantado": n}
