"""Finder entry point for the in-memory portfolio only."""
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def show(url):
    try:
        subprocess.run(["/usr/bin/open", url], check=True, timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        print("Copia l’indirizzo qui sopra nel browser.", flush=True)


def main(args):
    if args not in ([], ["--check"]):
        print("Opzione non prevista. Usa il doppio clic per aprire la demo.")
        return 2
    if sys.version_info < (3, 9):
        print("Serve Python 3.9 o successivo.")
        return 1
    try:
        from acc.portfolio import demo, local_server, render

        sample = demo(datetime.now(timezone.utc))
        render(sample, True)
        if args:
            print("Demo pronta. Nessun server avviato.")
            return 0
        with local_server(None, sample, 0) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print("AI Command Center · Demo locale con dati di esempio")
            print("Lascia aperto il Terminale. Per fermare la demo premi Ctrl+C.")
            print(url, flush=True)
            show(url)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nDemo terminata. Puoi chiudere questa finestra.")
    except (ImportError, OSError, RuntimeError, ValueError):
        print("Avvio impossibile. Controlla la cartella e consulta GUIDA-MAC.md.")
        return 1
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.exit(main(sys.argv[1:]))
