"""
PROGRAMASGT · Pruebas automáticas del sitio (las corre GitHub Actions)

Sirve el sitio en 127.0.0.1, así que la tienda y el panel usan la base de
PRUEBAS (nunca la real). Revisa:
  1. Que todos los archivos JS tengan sintaxis válida.
  2. Que la tienda cargue sus productos sin errores ni bloqueos de la CSP.
  3. Que las páginas de pedido y confirmación muestren bien el aviso 429.
  4. Que el panel deje entrar con contraseña + código de verificación y
     cargue el Inicio (solo si están los secretos PRUEBA_CLAVE y PRUEBA_TOTP).

Si algo falla, termina con código 1 y GitHub marca la prueba en rojo.
Los secretos se leen de variables de entorno y nunca se imprimen.
"""
import base64
import contextlib
import functools
import hashlib
import hmac
import http.server
import json
import os
import pathlib
import struct
import subprocess
import sys
import threading
import time

from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PUERTO = 8899
BASE = f"http://127.0.0.1:{PUERTO}"
BASE_PRUEBAS = "ylndlnczkcjcctrowyti"
BASE_REAL = "ofsxybmioxyezjnzvvwj"

fallas = []


EN_GITHUB = os.environ.get("GITHUB_ACTIONS") == "true"


def avisar(texto):
    """En GitHub, cada falla queda como anotación visible en la corrida."""
    if EN_GITHUB:
        print("::error title=Prueba fallida::" + " ".join(texto.split())[:900])


def revisar(condicion, texto):
    print(("  OK     " if condicion else "  FALLA  ") + texto)
    if not condicion:
        fallas.append(texto)
        avisar(texto)


def codigo_totp(secreto):
    # Tolera espacios, saltos de línea y guiones al copiar la clave
    secreto = "".join(c for c in secreto.upper() if c.isalnum())
    clave = base64.b32decode(secreto + "=" * (-len(secreto) % 8))
    h = hmac.new(clave, struct.pack(">Q", int(time.time() // 30)), hashlib.sha1).digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000).zfill(6)


@contextlib.contextmanager
def servidor():
    class Silencioso(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    manejador = functools.partial(Silencioso, directory=str(RAIZ))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), manejador)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    try:
        yield
    finally:
        srv.shutdown()


def pagina(nav, errores, nombre):
    p = nav.new_page(viewport={"width": 1366, "height": 900})
    p.on("pageerror", lambda e: errores.append(f"[{nombre}] JS: {e}"))
    p.on("console", lambda m: m.type == "error" and "Failed to load resource" not in m.text
         and errores.append(f"[{nombre}] {m.text[:160]}"))
    return p


def main():
    print("1. Sintaxis de los archivos JS")
    for js in sorted(RAIZ.glob("jasuel/js/*.js")):
        r = subprocess.run(["node", "--check", str(js)], capture_output=True, text=True)
        revisar(r.returncode == 0, f"sintaxis de {js.relative_to(RAIZ)}")
    for js in sorted(RAIZ.glob("panel/js/*.js")):
        # Son módulos ES: se revisan como .mjs
        copia = js.with_suffix(".mjs.tmp.mjs")
        copia.write_text(js.read_text(encoding="utf-8"), encoding="utf-8")
        r = subprocess.run(["node", "--check", str(copia)], capture_output=True, text=True)
        copia.unlink()
        revisar(r.returncode == 0, f"sintaxis de {js.relative_to(RAIZ)}")

    with servidor(), sync_playwright() as pw:
        nav = pw.chromium.launch()
        hosts = set()

        print("2. Tienda Jasuel (base de pruebas)")
        errores = []
        p = pagina(nav, errores, "tienda")
        p.on("request", lambda r: ".supabase.co" in r.url and hosts.add(r.url.split("/")[2].split(".")[0]))
        p.goto(BASE + "/jasuel/")
        # (la CSP prohíbe eval, así que se espera con un selector, no con wait_for_function)
        p.wait_for_selector("#rejilla > *", timeout=20000)
        revisar(p.locator("#rejilla > *").count() > 0, "la tienda muestra productos")
        revisar(p.evaluate("document.documentElement.dataset.ambiente") == "pruebas",
                "muestra la etiqueta AMBIENTE DE PRUEBAS")
        for ruta in ["/jasuel/carrito/", "/jasuel/politicas/", "/jasuel/404.html", "/"]:
            p.goto(BASE + ruta)
            p.wait_for_timeout(1500)
        revisar(not errores, "páginas de la tienda sin errores ni bloqueos de la CSP"
                + ("" if not errores else ": " + " | ".join(errores[:3])))
        revisar(BASE_REAL not in hosts, "la tienda NO tocó la base real")

        print("3. Aviso de 'demasiados intentos' (429)")
        cuerpo = json.dumps({"code": "limite_alcanzado", "message": "demasiadas_solicitudes",
                             "details": "300", "hint": "Espera 300 segundos"})
        p = pagina(nav, [], "429")
        p.route("**/rpc/consultar_pedido", lambda r: r.fulfill(
            status=429, content_type="application/json", headers={"Retry-After": "300"}, body=cuerpo))
        p.goto(BASE + "/jasuel/pedido/")
        p.fill("#eCodigo", "JAS0001")
        p.fill("#eTelefono", "55555555")
        p.click("form button[type=submit]")
        p.wait_for_selector("#eError:not([hidden])")
        revisar("5 minutos" in p.inner_text("#eError"), "'Estado de mi pedido' dice cuánto esperar")

        print("4. Panel: entrar con contraseña + código")
        clave, totp = os.environ.get("PRUEBA_CLAVE"), os.environ.get("PRUEBA_TOTP")
        if not (clave and totp):
            print("  (sin los secretos PRUEBA_CLAVE y PRUEBA_TOTP: se salta esta parte)")
        else:
            errores = []
            p = pagina(nav, errores, "panel")
            p.on("request", lambda r: ".supabase.co" in r.url and hosts.add(r.url.split("/")[2].split(".")[0]))
            p.goto(BASE + "/panel/")
            p.fill("#loginCorreo", os.environ.get("PRUEBA_CORREO", "prueba@programasgt.art"))
            p.fill("#loginClave", clave)
            p.click("#loginBoton")
            p.wait_for_selector("#vistaVerificar:not([hidden]), #loginError:not([hidden])", timeout=20000)
            revisar(p.is_visible("#vistaVerificar"), "tras la contraseña pide el código de verificación")
            if p.is_visible("#vistaVerificar"):
                p.fill("#mfaCodigo", codigo_totp(totp))
                p.click("#mfaBoton")
                p.wait_for_selector("#kpis .tarjeta", timeout=20000)
                revisar(p.locator("#kpis .tarjeta").count() == 4, "con el código entra y carga el Inicio")
                revisar(not errores, "panel sin errores" + ("" if not errores else ": " + " | ".join(errores[:3])))
            revisar(BASE_REAL not in hosts, "el panel NO tocó la base real")

        nav.close()

    print()
    if fallas:
        print(f"{len(fallas)} prueba(s) fallaron.")
        sys.exit(1)
    print("Todas las pruebas pasaron.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # una excepción también queda anotada (sin secretos: no se imprimen)
        avisar(f"{type(e).__name__}: {e}")
        raise
