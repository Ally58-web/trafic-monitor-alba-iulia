"""
Sistem inteligent de monitorizare a traficului — punct de intrare.

Rulează o simulare a unei rețele rutiere cu 6 intersecții, semafoare
adaptive (durata fazei verzi se ajustează după congestie), alerte
automate și înregistrare persistentă în SQLite. Un dashboard live
rulează în terminal cât timp simularea este activă.

Exemple:
    python main.py                        # rulează 60s, cu dashboard live
    python main.py --durata 120           # rulează 120s
    python main.py --fara-dashboard        # rulează silențios, doar loghează
    python main.py --interval 0.5          # tick la fiecare 0.5s (mai rapid)
"""

import argparse
import time
from collections import deque

from rich.live import Live
from rich.console import Console

from simulation import SimulareTrafic
from storage import BazaDeDate
from dashboard import construieste_layout
from report import genereaza_raport, tipareste_rezumat
from risc_treceri import TRECERI_EXEMPLU, tipareste_clasament

console = Console()


def ruleaza(durata: float, interval: float, cale_db: str, cu_dashboard: bool, seed):
    db = BazaDeDate(cale_db)
    alerte_recente = deque(maxlen=50)

    def la_alerta(alerta):
        alerte_recente.append(alerta)
        db.salveaza_alerta(alerta)
        if not cu_dashboard:
            simbol = "!!" if alerta.nivel == "danger" else "! "
            console.print(f"[{alerta.ora()}] {simbol} {alerta.mesaj}",
                          style="bright_red" if alerta.nivel == "danger" else "yellow")

    sim = SimulareTrafic(seed=seed, on_alerta=la_alerta)

    console.print("[bold cyan]ALBA-TCC[/bold cyan] — pornire sistem de monitorizare trafic")
    console.print(f"  Durată sesiune: {durata:.0f}s   ·   Interval eșantionare: {interval:.1f}s   "
                   f"·   Bază de date: {cale_db}\n")

    timp_scurs = 0.0
    ultimul_salvat = 0.0
    interval_salvare_db = 2.0  # salvăm în DB o dată la ~2s, nu la fiecare tick

    if cu_dashboard:
        with Live(construieste_layout(sim, alerte_recente, len(alerte_recente)),
                  console=console, refresh_per_second=4, screen=False) as live:
            while timp_scurs < durata:
                sim.tick(dt=interval)
                timp_scurs += interval
                if timp_scurs - ultimul_salvat >= interval_salvare_db:
                    db.salveaza_masuratori(sim.drumuri)
                    ultimul_salvat = timp_scurs
                live.update(construieste_layout(sim, alerte_recente, len(alerte_recente)))
                time.sleep(min(interval, 0.5))
    else:
        while timp_scurs < durata:
            sim.tick(dt=interval)
            timp_scurs += interval
            if timp_scurs - ultimul_salvat >= interval_salvare_db:
                db.salveaza_masuratori(sim.drumuri)
                ultimul_salvat = timp_scurs
            time.sleep(min(interval, 0.5))

    db.salveaza_masuratori(sim.drumuri)  # eșantion final

    console.print("\n[bold green]Sesiune încheiată.[/bold green] Se generează raportul...")
    cale_png = genereaza_raport(db)
    tipareste_rezumat(db)
    console.print(f"[bold]Grafic salvat:[/bold] {cale_png}")
    console.print(f"[bold]Bază de date:[/bold]  {cale_db}\n")

    db.inchide()


def main():
    parser = argparse.ArgumentParser(description="Sistem inteligent de monitorizare a traficului")
    parser.add_argument("--durata", type=float, default=60,
                         help="Durata simulării în secunde (implicit 60)")
    parser.add_argument("--interval", type=float, default=1.0,
                         help="Pasul de timp simulat per tick, în secunde (implicit 1.0)")
    parser.add_argument("--db", type=str, default="trafic.db",
                         help="Calea fișierului SQLite pentru istoric (implicit trafic.db)")
    parser.add_argument("--fara-dashboard", action="store_true",
                         help="Rulează fără interfața live în terminal (doar loghează evenimente)")
    parser.add_argument("--seed", type=int, default=None,
                         help="Sămânță aleatoare, pentru rezultate reproductibile")
    parser.add_argument("--risc", action="store_true",
                         help="Afișează doar clasamentul de risc al trecerilor de pietoni și iese "
                              "(nu rulează simularea de trafic)")
    args = parser.parse_args()

    if args.risc:
        tipareste_clasament(TRECERI_EXEMPLU)
        return

    ruleaza(
        durata=args.durata,
        interval=args.interval,
        cale_db=args.db,
        cu_dashboard=not args.fara_dashboard,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
