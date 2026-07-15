"""
Modul de evaluare a riscului pe treceri de pietoni.

Nu este un algoritm oficial de audit rutier — e un instrument de
prioritizare, gândit să scoată în evidență trecerile care merită
o inspecție prioritară din partea autorităților, combinând factori
cunoscuți a influența gravitatea accidentelor pietonale:
viteza admisă, numărul de benzi, volumul de trafic, iluminatul,
prezența semaforizării și istoricul de accidente.

Scorul (0-100) NU este o predicție și nu înlocuiește un audit de
siguranță rutieră; e un clasament relativ, util pentru a decide
unde se alocă atenția / resursele mai întâi.
"""

from dataclasses import dataclass, field


@dataclass
class TrecerePietoni:
    nume: str
    strada: str
    numar_benzi: int              # benzi de circulație de traversat, ambele sensuri
    viteza_admisa_kmh: int        # limita legală de viteză pe arteră
    trafic_auto_zilnic_estimat: int   # vehicule/zi, estimare
    trafic_pietonal_zilnic_estimat: int
    are_semafor: bool
    are_iluminat_corespunzator: bool
    are_insula_refugiu: bool
    accidente_ultimii_5_ani: int = 0
    accidente_mortale_ultimii_5_ani: int = 0
    note: str = ""

    def scor_risc(self) -> float:
        """
        Scor 0-100, mai mare = risc mai ridicat.
        Ponderile sunt euristice (bazate pe factori de risc cunoscuți din
        literatura de siguranță rutieră), nu rezultatul unui model calibrat
        statistic pe date reale ale orașului.
        """
        scor = 0.0

        # Lățimea traversării fără refugiu crește expunerea pietonului
        scor += min(self.numar_benzi, 6) * 6.5
        if self.numar_benzi >= 4 and not self.are_insula_refugiu:
            scor += 10

        # Viteza admisă — relația viteză/letalitate impact e puternic neliniară
        if self.viteza_admisa_kmh >= 70:
            scor += 22
        elif self.viteza_admisa_kmh >= 50:
            scor += 14
        elif self.viteza_admisa_kmh >= 40:
            scor += 7

        # Absența semaforizării pe artere late/aglomerate
        if not self.are_semafor:
            scor += 12
            if self.numar_benzi >= 4:
                scor += 6

        if not self.are_iluminat_corespunzator:
            scor += 6

        # Expunere: trafic auto mare + trafic pietonal mare = interacțiuni frecvente
        scor += min(self.trafic_auto_zilnic_estimat / 2000, 10)
        scor += min(self.trafic_pietonal_zilnic_estimat / 500, 8)

        # Istoric — cel mai puternic semnal disponibil
        scor += min(self.accidente_ultimii_5_ani * 4, 20)
        scor += min(self.accidente_mortale_ultimii_5_ani * 15, 30)

        return round(min(scor, 100), 1)

    def nivel_risc(self) -> str:
        s = self.scor_risc()
        if s >= 65:
            return "CRITIC"
        if s >= 45:
            return "RIDICAT"
        if s >= 25:
            return "MODERAT"
        return "SCĂZUT"


# Set de exemplu, cu cele două treceri aflate în atenție și câteva altele
# pentru comparație. Datele de trafic/infrastructură sunt ESTIMĂRI folosite
# pentru demonstrație — pentru o evaluare reală, aceste câmpuri trebuie
# completate cu date oficiale (Primărie / Poliția Rutieră / măsurători).
TRECERI_EXEMPLU = [
    TrecerePietoni(
        nume="Trecere Bd. Tudor Vladimirescu (zona centrală)",
        strada="Tudor Vladimirescu",
        numar_benzi=4,
        viteza_admisa_kmh=50,
        trafic_auto_zilnic_estimat=14000,
        trafic_pietonal_zilnic_estimat=3500,
        are_semafor=False,
        are_iluminat_corespunzator=True,
        are_insula_refugiu=False,
        accidente_ultimii_5_ani=3,
        accidente_mortale_ultimii_5_ani=1,
        note="Accident mortal 14.07.2026 — femeie de 62 ani, traversare regulamentară.",
    ),
    TrecerePietoni(
        nume="Trecere Str. Avram Iancu (centrul de jos)",
        strada="Avram Iancu",
        numar_benzi=2,
        viteza_admisa_kmh=50,
        trafic_auto_zilnic_estimat=9000,
        trafic_pietonal_zilnic_estimat=2800,
        are_semafor=False,
        are_iluminat_corespunzator=True,
        are_insula_refugiu=False,
        accidente_ultimii_5_ani=2,
        accidente_mortale_ultimii_5_ani=0,
        note="Accident 14.07.2026 — femeie de 77 ani rănită, traversare regulamentară.",
    ),
    TrecerePietoni(
        nume="Trecere Bd. Ferdinand I (zona pieței)",
        strada="Bd. Ferdinand I",
        numar_benzi=2,
        viteza_admisa_kmh=50,
        trafic_auto_zilnic_estimat=7000,
        trafic_pietonal_zilnic_estimat=4200,
        are_semafor=True,
        are_iluminat_corespunzator=True,
        are_insula_refugiu=True,
        accidente_ultimii_5_ani=0,
        accidente_mortale_ultimii_5_ani=0,
    ),
    TrecerePietoni(
        nume="Trecere Calea Moților (zona rezidențială)",
        strada="Calea Moților",
        numar_benzi=2,
        viteza_admisa_kmh=50,
        trafic_auto_zilnic_estimat=5000,
        trafic_pietonal_zilnic_estimat=1200,
        are_semafor=False,
        are_iluminat_corespunzator=False,
        are_insula_refugiu=False,
        accidente_ultimii_5_ani=1,
        accidente_mortale_ultimii_5_ani=0,
    ),
]


def clasament(treceri: list[TrecerePietoni]) -> list[TrecerePietoni]:
    return sorted(treceri, key=lambda t: -t.scor_risc())


def tipareste_clasament(treceri: list[TrecerePietoni]):
    print("\n" + "=" * 78)
    print("  CLASAMENT RISC — TRECERI DE PIETONI")
    print("  (instrument de prioritizare, nu audit oficial de siguranță rutieră)")
    print("=" * 78)
    for t in clasament(treceri):
        print(f"\n  [{t.nivel_risc():<8}] scor {t.scor_risc():>5.1f}/100  —  {t.nume}")
        print(f"             benzi: {t.numar_benzi}  ·  viteză admisă: {t.viteza_admisa_kmh} km/h  ·  "
              f"semafor: {'da' if t.are_semafor else 'NU'}  ·  refugiu: {'da' if t.are_insula_refugiu else 'NU'}")
        print(f"             accidente (5 ani): {t.accidente_ultimii_5_ani}  ·  "
              f"mortale: {t.accidente_mortale_ultimii_5_ani}")
        if t.note:
            print(f"             notă: {t.note}")
    print("\n" + "=" * 78 + "\n")


if __name__ == "__main__":
    tipareste_clasament(TRECERI_EXEMPLU)
