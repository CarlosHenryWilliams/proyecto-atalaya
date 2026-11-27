"""Servidor web: API + panel. Uso: uvicorn app:app --port 8000"""
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from monitor import BD, Monitor


class SitioNuevo(BaseModel):
    nombre: str
    url: str


@asynccontextmanager
async def vida(app):
    app.state.monitor = m = Monitor(BD("monitor.db"), intervalo=int(os.getenv("INTERVALO", 10)))
    await m.iniciar()
    yield
    await m.apagar()  # Ctrl+C: cierre ordenado


app = FastAPI(lifespan=vida)


def mon() -> Monitor:
    return app.state.monitor


@app.get("/")
def inicio():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/api/estado")
def estado():
    m = mon()
    return {"sitios": list(m.estado.values()), "intervalo": m.intervalo,
            "cola": m.cola.qsize(), "ciclo_ms": m.ciclo_ms}


@app.get("/api/eventos")
async def eventos():
    filas = await asyncio.to_thread(
        mon().bd.consultar,
        "SELECT e.ts, s.nombre, e.tipo, e.detalle FROM eventos e "
        "LEFT JOIN sitios s ON s.id = e.sitio_id ORDER BY e.id DESC LIMIT 15")
    return [dict(ts=f[0], sitio=f[1] or "(sitio eliminado)", tipo=f[2], detalle=f[3]) for f in filas]


@app.post("/api/sitios")
async def agregar(s: SitioNuevo):
    if not s.url.startswith(("http://", "https://")):
        raise HTTPException(422, "La dirección debe empezar con http:// o https://")
    id_ = await mon().agregar(s.nombre.strip(), s.url.strip())
    if id_ is None:
        raise HTTPException(409, "Esa dirección ya está cargada")
    return {"id": id_}


@app.delete("/api/sitios/{id_}")
async def quitar(id_: int):
    await mon().quitar(id_)
    return {"ok": True}


@app.post("/api/demo/{cantidad}")
async def demo(cantidad: int):
    for i in range(1, min(cantidad, 200) + 1):
        await mon().agregar(f"Sitio de prueba {i}", f"http://127.0.0.1:9000/sitio/{i}")
    return {"ok": True}
@app.get("/style.css")
def estilos():
    return FileResponse(Path(__file__).parent / "style.css")