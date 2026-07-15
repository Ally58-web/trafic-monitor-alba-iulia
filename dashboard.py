"""Dashboard live in terminal, folosind rich."""

import time
from collections import deque

from rich.console import Console, Group
from rich.table import Table
from rich.panel import Panel
from rich.layout import Layout
from rich.text import Text
from rich.align import Align

from models import NivelCongestie, StareSemafor
from simulation import SimulareTrafic

CULOARE_NIVEL = {
    NivelCongestie.FLUID: "bright_green",
    NivelCongestie.MODERAT: "yellow",
    NivelCongestie.CONGESTIONAT: "bright_red",
}

CULOARE_SEMAFOR = {
    StareSemafor.VERDE: "bright_green",
    StareSemafor.GALBEN: "yellow",
    StareSemafor.ROSU: "bright_red",
}

SIMBOL_SEMAFOR = {
    StareSemafor.VERDE: "\u25cf",
    StareSemafor.GALBEN: "\u25cf",
    StareSemafor.ROSU: "\u25cf",
}


def _bara_congestie(valoare: float, lungime: int = 16) -> Text:
    umplut = round(valoare * lungime)
    nivel = NivelCongestie.din_valoare(valoare)
    culoare = CULOARE_NIVEL[nivel]
    txt = Text()
    txt.append("\u2588" * umplut, style=culoare)
    txt.append("\u2591" * (lungime - umplut), style="grey35")
    txt.append(f"  {round(valoare*100):>3d}%", style=culoare)
    return txt


def construieste_tabel_drumuri(sim: SimulareTrafic) -> Table:
    tabel = Table(title="Artere monitorizate", expand=True, title_style="bold cyan")
    tabel.add_column("Traseu", style="white", ratio=3)
    tabel.add_column("Congestie", ratio=3)
    tabel.add_column("Viteză", justify="right", ratio=1)
    tabel.add_column("Vehicule", justify="right", ratio=1)
    for d in sorted(sim.drumuri, key=lambda x: -x.congestie):
        tabel.add_row(
            d.nume,
            _bara_congestie(d.congestie),
            f"{d.viteza_medie_kmh:.0f} km/h",
            str(d.vehicule_estimate),
        )
    return tabel


def construieste_tabel_semafoare(sim: SimulareTrafic) -> Table:
    tabel = Table(title="Semafoare adaptive", expand=True, title_style="bold cyan")
    tabel.add_column("Intersecție")
    tabel.add_column("Stare", justify="center")
    tabel.add_column("Timp fază", justify="right")
    tabel.add_column("Vehicule", justify="right")
    for nod in sim.intersectii.values():
        culoare = CULOARE_SEMAFOR[nod.stare_semafor]
        stare_txt = Text(f"{SIMBOL_SEMAFOR[nod.stare_semafor]} {nod.stare_semafor.value.upper()}", style=culoare)
        tabel.add_row(nod.nume, stare_txt, f"{max(0, nod.timp_ramas_faza):.0f}s", str(nod.numar_vehicule))
    return tabel


def construieste_panou_alerte(alerte_recente: deque) -> Panel:
    if not alerte_recente:
        continut = Text("Niciun eveniment înregistrat încă.", style="grey50")
    else:
        continut = Text()
        for a in list(alerte_recente)[-6:][::-1]:
            culoare = "bright_red" if a.nivel == "danger" else "yellow"
            continut.append(f"[{a.ora()}] ", style="grey50")
            continut.append(f"{a.mesaj}\n", style=culoare)
    return Panel(continut, title="Alerte", border_style="red", title_align="left")


def construieste_panou_statistici(sim: SimulareTrafic, nr_alerte: int) -> Panel:
    cong = sim.congestie_medie()
    culoare = CULOARE_NIVEL[NivelCongestie.din_valoare(cong)]
    txt = Text()
    txt.append(f"Vehicule active:  ", style="grey70"); txt.append(f"{sim.total_vehicule()}\n", style="bold white")
    txt.append(f"Viteză medie:     ", style="grey70"); txt.append(f"{sim.viteza_medie()} km/h\n", style="bold white")
    txt.append(f"Indice congestie: ", style="grey70"); txt.append(f"{round(cong*100)}%\n", style=f"bold {culoare}")
    txt.append(f"Alerte emise:     ", style="grey70"); txt.append(f"{nr_alerte}\n", style="bold white")
    txt.append(f"Timp simulare:    ", style="grey70"); txt.append(f"{round(sim.timp_simulare_s)}s", style="bold white")
    return Panel(txt, title="Indicatori live", border_style="cyan", title_align="left")


def construieste_layout(sim: SimulareTrafic, alerte_recente: deque, nr_alerte: int) -> Layout:
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="corp"),
    )
    layout["corp"].split_row(
        Layout(name="stanga", ratio=2),
        Layout(name="dreapta", ratio=1),
    )
    layout["stanga"].split_column(
        Layout(construieste_tabel_drumuri(sim), name="drumuri"),
        Layout(construieste_tabel_semafoare(sim), name="semafoare"),
    )
    layout["dreapta"].split_column(
        Layout(construieste_panou_statistici(sim, nr_alerte), name="stats", size=9),
        Layout(construieste_panou_alerte(alerte_recente), name="alerte"),
    )

    ora = time.strftime("%H:%M:%S")
    header_txt = Text(f"  ALBA-TCC \u00b7 Centru de comandă trafic          {ora}", style="bold white on grey19")
    layout["header"].update(Align.left(header_txt, vertical="middle"))
    return layout
