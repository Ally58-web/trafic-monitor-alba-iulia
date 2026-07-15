"""Modele de date pentru sistemul de monitorizare trafic."""

from dataclasses import dataclass, field
from enum import Enum
import time


class NivelCongestie(str, Enum):
    FLUID = "fluid"
    MODERAT = "moderat"
    CONGESTIONAT = "congestionat"

    @staticmethod
    def din_valoare(v: float) -> "NivelCongestie":
        if v > 0.75:
            return NivelCongestie.CONGESTIONAT
        if v > 0.40:
            return NivelCongestie.MODERAT
        return NivelCongestie.FLUID


class StareSemafor(str, Enum):
    VERDE = "verde"
    GALBEN = "galben"
    ROSU = "rosu"


@dataclass
class Intersectie:
    id: str
    nume: str
    numar_vehicule: int = 0
    stare_semafor: StareSemafor = StareSemafor.ROSU
    timp_ramas_faza: float = 0.0
    ciclu_de_baza: float = 25.0   # secunde verde, în condiții normale
    ciclu_extins_max: float = 45.0  # secunde verde maxim, când e aglomerat

    def __post_init__(self):
        self.timp_ramas_faza = self.ciclu_de_baza


@dataclass
class Drum:
    id: str
    nod_a: str
    nod_b: str
    nume: str
    congestie: float = 0.3          # valoare reală curentă (0..1)
    congestie_tinta: float = 0.3    # spre ce valoare tinde (simulează trafic real)
    viteza_medie_kmh: float = 45.0
    capacitate_max_vehicule: int = 120

    @property
    def nivel(self) -> NivelCongestie:
        return NivelCongestie.din_valoare(self.congestie)

    @property
    def vehicule_estimate(self) -> int:
        return round(self.congestie * self.capacitate_max_vehicule)


@dataclass
class Alerta:
    mesaj: str
    nivel: str  # "warn" | "danger"
    drum_id: str
    timestamp: float = field(default_factory=time.time)

    def ora(self) -> str:
        return time.strftime("%H:%M:%S", time.localtime(self.timestamp))
