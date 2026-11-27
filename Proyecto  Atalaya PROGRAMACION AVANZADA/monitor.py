"""Núcleo: chequeos concurrentes con asyncio, estado por sitio y cola de alertas."""
import asyncio
import sqlite3
import threading
import time

import httpx

from notificadores import notificar


class BD:
    """SQLite compartido entre hilos: un Lock serializa el acceso."""

    def __init__(self, ruta):
        self.con = sqlite3.connect(ruta, check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.con.executescript(
                """CREATE TABLE IF NOT EXISTS sitios(
                       id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT, url TEXT UNIQUE);
                   CREATE TABLE IF NOT EXISTS eventos(
                       id INTEGER PRIMARY KEY AUTOINCREMENT, sitio_id INTEGER,
                       ts REAL, tipo TEXT, detalle TEXT);"""
            )

    def ejecutar(self, sql, args=()):
        with self.lock:
            try:
                cur = self.con.execute(sql, args)
                self.con.commit()
                return cur
            except Exception:
                self.con.rollback()
                raise

    def consultar(self, sql, args=()):
        with self.lock:
            return self.con.execute(sql, args).fetchall()


class Monitor:
    def __init__(self, bd, intervalo=10, simultaneos=20, umbral=2):
        self.bd, self.intervalo, self.umbral = bd, intervalo, umbral
        self.sem = asyncio.Semaphore(simultaneos)  # tope de chequeos a la vez
        self.cola = asyncio.Queue()                # alertas pendientes de envío
        self.detener = asyncio.Event()             # señal de apagado ordenado
        self.estado = {}                           # id -> estado actual del sitio
        self.ciclo_ms = None
        for id_, nombre, url in bd.consultar("SELECT id, nombre, url FROM sitios"):
            self._registrar(id_, nombre, url)

    def _registrar(self, id_, nombre, url):
        self.estado[id_] = dict(id=id_, nombre=nombre, url=url, arriba=None, ms=None,
                                detalle="", fallos=0, desde=None, chequeado=None)

    async def agregar(self, nombre, url):
        try:
            cur = await asyncio.to_thread(
                self.bd.ejecutar, "INSERT INTO sitios(nombre, url) VALUES(?, ?)", (nombre, url))
        except sqlite3.IntegrityError:
            return None  # URL repetida
        self._registrar(cur.lastrowid, nombre, url)
        return cur.lastrowid

    async def quitar(self, id_):
        self.estado.pop(id_, None)
        await asyncio.to_thread(self.bd.ejecutar, "DELETE FROM sitios WHERE id = ?", (id_,))

    # ---- chequeo ----
    async def chequear(self, s):
        async with self.sem:
            t0 = time.perf_counter()
            try:
                r = await self.http.get(s["url"], timeout=5, follow_redirects=True)
                ok, detalle = r.status_code < 400, f"HTTP {r.status_code}"
            except Exception as e:
                ok, detalle = False, type(e).__name__
            ms = round((time.perf_counter() - t0) * 1000)
        self._actualizar(s, ok, detalle, ms)

    def _actualizar(self, s, ok, detalle, ms):
        # No hay await entre leer y escribir el estado: en asyncio esto es atómico,
        # y como cada ciclo espera a todos los chequeos, un sitio nunca se revisa dos veces a la vez.
        ahora = time.time()
        s.update(ms=ms, detalle=detalle, chequeado=ahora)
        if ok:
            s["fallos"] = 0
            if s["arriba"] is False:
                self._alerta(s, "recuperacion", f"Estuvo caído {int(ahora - s['desde'])} s")
            if s["arriba"] is not True:
                s["arriba"], s["desde"] = True, ahora
        else:
            s["fallos"] += 1
            # Se avisa solo al CAMBIAR de estado y tras varios fallos seguidos (evita spam y falsas alarmas).
            if s["fallos"] >= self.umbral and s["arriba"] is not False:
                s["arriba"], s["desde"] = False, ahora
                self._alerta(s, "caida", f"{detalle}, {s['fallos']} chequeos fallidos seguidos")

    def _alerta(self, s, tipo, detalle):
        icono, titulo = ("🔴", "CAÍDO") if tipo == "caida" else ("🟢", "RECUPERADO")
        texto = f"{icono} {s['nombre']} {titulo}\n{s['url']}\n{detalle}"
        self.cola.put_nowait({"id": s["id"], "tipo": tipo, "detalle": detalle, "texto": texto})

    # ---- tareas de fondo ----
    async def ciclo(self):
        while not self.detener.is_set():
            t0 = time.perf_counter()
            sitios = list(self.estado.values())
            await asyncio.gather(*(self.chequear(s) for s in sitios), return_exceptions=True)
            self.ciclo_ms = round((time.perf_counter() - t0) * 1000)
            try:  # espera el intervalo, pero se despierta enseguida si piden apagar
                await asyncio.wait_for(self.detener.wait(), self.intervalo)
            except asyncio.TimeoutError:
                pass

    async def trabajador_alertas(self):
        """Consumidor: si Telegram, el monitoreo no se frena."""
        while True:
            item = await self.cola.get()
            try:
                await asyncio.to_thread(
                    self.bd.ejecutar,
                    "INSERT INTO eventos(sitio_id, ts, tipo, detalle) VALUES(?, ?, ?, ?)",
                    (item["id"], time.time(), item["tipo"], item["detalle"]))
                await notificar(item["texto"])
            except Exception as e:
                print("[error al procesar alerta]", e)
            finally:
                self.cola.task_done()

    async def iniciar(self):
        self.http = httpx.AsyncClient()
        self.tareas = [asyncio.create_task(self.ciclo()),
                       asyncio.create_task(self.trabajador_alertas())]

    async def apagar(self):
        self.detener.set()
        await self.tareas[0]       # termina el ciclo en curso
        await self.cola.join()     # envía las alertas pendientes antes de cerrar
        self.tareas[1].cancel()
        await asyncio.gather(self.tareas[1], return_exceptions=True)
        await self.http.aclose()
