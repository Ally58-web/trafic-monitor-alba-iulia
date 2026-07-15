"""Motorul de simulare: evoluția traficului si logica adaptiva a semafoarelor."""

import random
from typing import Callable, Optional

from models import Intersectie, Drum, StareSemafor, NivelCongestie, Alerta


# Rețeaua orașului: 6 intersecții, 7 artere de legătură (grid 3x2).
DEFINITIE_NODURI = [
    ("A", "Piața Cetății"),
    ("B", "Bd. Transilvaniei"),
    ("C", "Calea Moților"),
    ("D", "Str. Arieșului"),
    ("E", "Bd. Ferdinand I"),
    ("F", "Str. Unirii"),
]

DEFINITIE_DRUMURI = [
    ("A", "B"), ("B", "C"),
    ("D", "E"), ("E", "F"),
    ("A", "D"), ("B", "E"), ("C", "F"),
]


class SimulareTrafic:
    """
    Simulează o rețea rutieră: evoluția congestiei pe fiecare arteră,
    controlul adaptiv al semafoarelor (fazele se prelungesc automat pe
    direcțiile aglomerate) și generarea de alerte când congestia trece
    de praguri critice.
    """

    def __init__(self, seed: Optional[int] = None,
                 on_alerta: Optional[Callable[[Alerta], None]] = None):
        if seed is not None:
            random.seed(seed)

        self.intersectii: dict[str, Intersectie] = {
            nid: Intersectie(id=nid, nume=nume, numar_vehicule=random.randint(15, 55))
            for nid, nume in DEFINITIE_NODURI
        }

        self.drumuri: list[Drum] = []
        for i, (a, b) in enumerate(DEFINITIE_DRUMURI):
            congestie_initiala = random.uniform(0.15, 0.45)
            self.drumuri.append(Drum(
                id=f"R{i}",
                nod_a=a, nod_b=b,
                nume=f"{self.intersectii[a].nume} \u2192 {self.intersectii[b].nume}",
                congestie=congestie_initiala,
                congestie_tinta=congestie_initiala,
            ))

        self.on_alerta = on_alerta
        self._drumuri_alertate: set[str] = set()
        self.timp_simulare_s: float = 0.0
        self.istoric_congestie_medie: list[float] = []

    # ---------- Congestie ----------

    def _actualizeaza_congestie(self, dt: float):
        """Congestia țintă face un random-walk lin; valoarea reală o urmărește."""
        for drum in self.drumuri:
            variatie = random.uniform(-0.12, 0.14)
            drum.congestie_tinta = min(0.97, max(0.05, drum.congestie_tinta + variatie))
            drum.congestie += (drum.congestie_tinta - drum.congestie) * min(1.0, dt * 0.5)
            drum.viteza_medie_kmh = round(58 - drum.congestie * 42, 1)

    def _actualizeaza_vehicule_noduri(self):
        for nod in self.intersectii.values():
            drumuri_nod = [d for d in self.drumuri if nod.id in (d.nod_a, d.nod_b)]
            if not drumuri_nod:
                continue
            medie = sum(d.congestie for d in drumuri_nod) / len(drumuri_nod)
            tinta = round(medie * 90)
            nod.numar_vehicule = max(2, nod.numar_vehicule + round((tinta - nod.numar_vehicule) * 0.3))

    # ---------- Semafoare adaptive ----------

    def _actualizeaza_semafoare(self, dt: float):
        """
        Logica adaptivă: durata fazei verzi crește pe direcțiile cu
        congestie mare (până la ciclu_extins_max) și scade pe cele fluide,
        pentru a prioritiza artera cea mai aglomerată din nod.
        """
        for nod in self.intersectii.values():
            drumuri_nod = [d for d in self.drumuri if nod.id in (d.nod_a, d.nod_b)]
            congestie_nod = (sum(d.congestie for d in drumuri_nod) / len(drumuri_nod)
                              if drumuri_nod else 0.3)

            nod.timp_ramas_faza -= dt
            if nod.timp_ramas_faza > 0:
                continue

            # Tranziție de fază
            if nod.stare_semafor == StareSemafor.VERDE:
                nod.stare_semafor = StareSemafor.GALBEN
                nod.timp_ramas_faza = 3.0
            elif nod.stare_semafor == StareSemafor.GALBEN:
                nod.stare_semafor = StareSemafor.ROSU
                nod.timp_ramas_faza = 4.0
            else:
                nod.stare_semafor = StareSemafor.VERDE
                # Extinde verde proporțional cu congestia nodului
                extra = (nod.ciclu_extins_max - nod.ciclu_de_baza) * congestie_nod
                nod.timp_ramas_faza = nod.ciclu_de_baza + extra

    # ---------- Alerte ----------

    def _verifica_alerte(self):
        for drum in self.drumuri:
            nivel = drum.nivel
            if nivel == NivelCongestie.CONGESTIONAT and drum.id not in self._drumuri_alertate:
                self._emite_alerta(f"Aglomerație severă pe {drum.nume} "
                                    f"({round(drum.congestie * 100)}% capacitate)",
                                    "danger", drum.id)
                self._drumuri_alertate.add(drum.id)
            elif nivel == NivelCongestie.MODERAT and drum.id not in self._drumuri_alertate \
                    and random.random() < 0.08:
                self._emite_alerta(f"Trafic intensificat pe {drum.nume}", "warn", drum.id)
                self._drumuri_alertate.add(drum.id)
            elif nivel == NivelCongestie.FLUID:
                self._drumuri_alertate.discard(drum.id)

    def _emite_alerta(self, mesaj: str, nivel: str, drum_id: str):
        alerta = Alerta(mesaj=mesaj, nivel=nivel, drum_id=drum_id)
        if self.on_alerta:
            self.on_alerta(alerta)

    # ---------- Tick principal ----------

    def tick(self, dt: float = 1.0):
        self.timp_simulare_s += dt
        self._actualizeaza_congestie(dt)
        self._actualizeaza_vehicule_noduri()
        self._actualizeaza_semafoare(dt)
        self._verifica_alerte()
        self.istoric_congestie_medie.append(self.congestie_medie())

    # ---------- Statistici agregate ----------

    def congestie_medie(self) -> float:
        if not self.drumuri:
            return 0.0
        return sum(d.congestie for d in self.drumuri) / len(self.drumuri)

    def total_vehicule(self) -> int:
        return sum(n.numar_vehicule for n in self.intersectii.values())

    def viteza_medie(self) -> float:
        if not self.drumuri:
            return 0.0
        return round(sum(d.viteza_medie_kmh for d in self.drumuri) / len(self.drumuri), 1)

    def drum_cel_mai_aglomerat(self) -> Drum:
        return max(self.drumuri, key=lambda d: d.congestie)
