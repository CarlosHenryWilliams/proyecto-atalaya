"""Mide el tiempo de revisar N sitios variando la cantidad de chequeos simultáneos.
Con 1 simultáneo equivale a hacerlo en secuencia.
Requiere: uvicorn sitios_demo:app --port 9000   Uso: python benchmark.py 50
"""
import asyncio
import sys
import time

import httpx

N = int(sys.argv[1]) if len(sys.argv) > 1 else 50
URLS = [f"http://127.0.0.1:9000/sitio/{i}" for i in range(1, N + 1)]


async def uno(http, url, sem):
    async with sem:
        await http.get(url)


async def correr(limite):
    sem = asyncio.Semaphore(limite)
    async with httpx.AsyncClient() as http:
        t0 = time.perf_counter()
        await asyncio.gather(*(uno(http, u, sem) for u in URLS))
        return time.perf_counter() - t0


async def main():
    print(f"{N} sitios simulados, latencia de 100 a 500 ms cada uno")
    for limite in (1, 5, 10, 25, 50):
        print(f"simultáneos = {limite:>3}   tiempo = {await correr(limite):6.2f} s")


asyncio.run(main())
