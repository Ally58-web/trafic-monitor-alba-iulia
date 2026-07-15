"""
Prototip de monitorizare a unei treceri de pietoni, pe bază de video.

Detectează vehicule în mișcare (background subtraction), estimează
viteza lor aproximativă traversând două linii de calibrare cu distanță
reală cunoscută, detectează pietoni (HOG) în apropierea trecerii, și
semnalează situațiile în care un vehicul depășește viteza-prag ÎN
PREZENȚA unui pieton lângă trecere.

IMPORTANT — ce este și ce NU este acest instrument:
  - E un prototip demonstrativ, util pentru a arăta autorităților un
    concept funcțional (ex. ca anexă la o sesizare).
    NU e un radar omologat și nu poate fi folosit ca dovadă legală.
  - Precizia vitezei depinde total de calitatea calibrării: unghiul
    camerei, distorsiunea lentilei și distanța reală dintre cele două
    linii trebuie măsurate corect pe teren. O cameră neperpendiculară
    pe sensul de mers introduce erori sistematice mari.
  - Detecția de pietoni (HOG) e un detector general, nu unul optimizat
    pentru scene stradale reale — va rata cazuri (ocluzie, ploaie,
    întuneric) și va da și alarme false. Pentru desfășurare reală ar
    trebui înlocuit cu un model modern de detecție de obiecte.
  - Pentru o soluție reală, robustă, e nevoie de: cameră fixă calibrată
    corect, model de detecție antrenat pe scene similare, și validare
    împreună cu Poliția Rutieră / un inginer de trafic.

Utilizare:
    python monitor_trecere.py --video clip.mp4 --linia1 250 --linia2 400 \
        --distanta-metri 10 --viteza-max 50 --iesire adnotat.mp4

    python monitor_trecere.py --genereaza-test test.mp4   # creează un clip
                                                            # sintetic de test
"""

import argparse
import time
from dataclasses import dataclass, field

import cv2
import numpy as np


# ---------------------------------------------------------------------------
# Tracker simplu, pe bază de distanță între centroizi (fără dependențe extra)
# ---------------------------------------------------------------------------

@dataclass
class ObiectUrmarit:
    id: int
    centroid: tuple
    ultima_vazut: int  # index de frame
    timp_linia1: float | None = None
    timp_linia2: float | None = None
    viteza_kmh: float | None = None
    alertat: bool = False


class TrackerCentroid:
    def __init__(self, distanta_max_potrivire: int = 60, cadre_disparitie_max: int = 12):
        self.urmarite: dict[int, ObiectUrmarit] = {}
        self._urmator_id = 0
        self.distanta_max = distanta_max_potrivire
        self.cadre_disparitie_max = cadre_disparitie_max

    def actualizeaza(self, centroizi: list[tuple], frame_idx: int) -> dict[int, ObiectUrmarit]:
        if not centroizi:
            self._elimina_vechi(frame_idx)
            return self.urmarite

        id_existente = list(self.urmarite.keys())
        if not id_existente:
            for c in centroizi:
                self._adauga(c, frame_idx)
            return self.urmarite

        centroizi_existenti = np.array([self.urmarite[i].centroid for i in id_existente])
        centroizi_noi = np.array(centroizi)
        distante = np.linalg.norm(
            centroizi_existenti[:, None, :] - centroizi_noi[None, :, :], axis=2
        )

        potrivite_noi = set()
        potrivite_vechi = set()
        perechi = sorted(
            ((distante[i, j], i, j) for i in range(len(id_existente)) for j in range(len(centroizi))),
            key=lambda x: x[0],
        )
        for dist, i, j in perechi:
            if i in potrivite_vechi or j in potrivite_noi:
                continue
            if dist > self.distanta_max:
                continue
            oid = id_existente[i]
            self.urmarite[oid].centroid = centroizi[j]
            self.urmarite[oid].ultima_vazut = frame_idx
            potrivite_vechi.add(i)
            potrivite_noi.add(j)

        for j, c in enumerate(centroizi):
            if j not in potrivite_noi:
                self._adauga(c, frame_idx)

        self._elimina_vechi(frame_idx)
        return self.urmarite

    def _adauga(self, centroid, frame_idx):
        self.urmarite[self._urmator_id] = ObiectUrmarit(id=self._urmator_id, centroid=centroid, ultima_vazut=frame_idx)
        self._urmator_id += 1

    def _elimina_vechi(self, frame_idx):
        expirate = [oid for oid, o in self.urmarite.items()
                    if frame_idx - o.ultima_vazut > self.cadre_disparitie_max]
        for oid in expirate:
            del self.urmarite[oid]


# ---------------------------------------------------------------------------
# Monitor principal
# ---------------------------------------------------------------------------

class MonitorTrecere:
    def __init__(self, linia1_y: int, linia2_y: int, distanta_metri: float,
                 viteza_max_kmh: float, zona_pietoni=None):
        self.linia1_y = linia1_y
        self.linia2_y = linia2_y
        self.distanta_metri = distanta_metri
        self.viteza_max_kmh = viteza_max_kmh
        self.zona_pietoni = zona_pietoni  # listă de puncte (poligon), sau None = jumătatea inferioară

        self.back_sub = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=40, detectShadows=True)
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        self.tracker = TrackerCentroid()

        self.alerte: list[dict] = []
        self.frame_idx = 0

    def _detecteaza_vehicule(self, frame) -> list[tuple]:
        masca = self.back_sub.apply(frame)
        _, masca = cv2.threshold(masca, 200, 255, cv2.THRESH_BINARY)
        masca = cv2.morphologyEx(masca, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        masca = cv2.dilate(masca, np.ones((9, 9), np.uint8), iterations=2)

        contururi, _ = cv2.findContours(masca, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        centroizi = []
        for c in contururi:
            aria = cv2.contourArea(c)
            if aria < 900:  # ignoră zgomot / obiecte mici
                continue
            x, y, w, h = cv2.boundingRect(c)
            raport = w / max(h, 1)
            if raport < 0.6:  # filtrează formele foarte "înalte" (posibil pietoni), nu vehicule
                continue
            centroizi.append((x + w / 2, y + h / 2, w, h))
        return centroizi

    def _detecteaza_pietoni(self, frame):
        mic = cv2.resize(frame, (0, 0), fx=0.6, fy=0.6)
        dreptunghiuri, _ = self.hog.detectMultiScale(mic, winStride=(8, 8), padding=(8, 8), scale=1.05)
        rezultate = []
        for (x, y, w, h) in dreptunghiuri:
            rezultate.append((int(x / 0.6), int(y / 0.6), int(w / 0.6), int(h / 0.6)))
        return rezultate

    def _in_zona_pietoni(self, punct, dim_frame) -> bool:
        if self.zona_pietoni is None:
            return punct[1] > dim_frame[0] * 0.4  # implicit: jumătatea inferioară a cadrului
        poligon = np.array(self.zona_pietoni, dtype=np.int32)
        return cv2.pointPolygonTest(poligon, punct, False) >= 0

    def proceseaza_frame(self, frame, timp_curent: float):
        h, w = frame.shape[:2]
        vehicule_brute = self._detecteaza_vehicule(frame)
        centroizi = [(v[0], v[1]) for v in vehicule_brute]
        urmarite = self.tracker.actualizeaza(centroizi, self.frame_idx)

        pietoni = self._detecteaza_pietoni(frame)
        pieton_langa_trecere = any(
            self._in_zona_pietoni((x + wd // 2, y + ht), (h, w)) for (x, y, wd, ht) in pietoni
        )

        for obiect in urmarite.values():
            cy = obiect.centroid[1]
            if obiect.timp_linia1 is None and abs(cy - self.linia1_y) < 6:
                obiect.timp_linia1 = timp_curent
            if obiect.timp_linia2 is None and abs(cy - self.linia2_y) < 6 and obiect.timp_linia1 is not None:
                obiect.timp_linia2 = timp_curent
                dt = max(obiect.timp_linia2 - obiect.timp_linia1, 1e-3)
                viteza_ms = self.distanta_metri / dt
                obiect.viteza_kmh = round(viteza_ms * 3.6, 1)

                if obiect.viteza_kmh > self.viteza_max_kmh and not obiect.alertat:
                    obiect.alertat = True
                    self.alerte.append({
                        "frame": self.frame_idx,
                        "timp_s": round(timp_curent, 2),
                        "viteza_kmh": obiect.viteza_kmh,
                        "pieton_prezent": pieton_langa_trecere,
                        "nivel": "CRITIC" if pieton_langa_trecere else "atenționare",
                    })

        self.frame_idx += 1
        return {
            "vehicule": vehicule_brute,
            "urmarite": urmarite,
            "pietoni": pietoni,
            "pieton_langa_trecere": pieton_langa_trecere,
        }

    def deseneaza(self, frame, rezultat):
        h, w = frame.shape[:2]
        cv2.line(frame, (0, self.linia1_y), (w, self.linia1_y), (80, 200, 255), 2)
        cv2.line(frame, (0, self.linia2_y), (w, self.linia2_y), (80, 200, 255), 2)

        for (x, y, wd, ht) in rezultat["pietoni"]:
            cv2.rectangle(frame, (x, y), (x + wd, y + ht), (0, 220, 0), 2)
            cv2.putText(frame, "pieton", (x, y - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 0), 1)

        for obiect in rezultat["urmarite"].values():
            cx, cy = obiect.centroid
            culoare = (0, 255, 255)
            eticheta = f"#{obiect.id}"
            if obiect.viteza_kmh is not None:
                eticheta += f" {obiect.viteza_kmh:.0f} km/h"
                culoare = (0, 0, 255) if obiect.viteza_kmh > self.viteza_max_kmh else (0, 255, 0)
            cv2.circle(frame, (int(cx), int(cy)), 5, culoare, -1)
            cv2.putText(frame, eticheta, (int(cx) + 8, int(cy)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, culoare, 2)

        if rezultat["pieton_langa_trecere"]:
            cv2.putText(frame, "PIETON LÂNGĂ TRECERE", (12, 28), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (0, 220, 0), 2)

        return frame


# ---------------------------------------------------------------------------
# Rulare pe fișier video
# ---------------------------------------------------------------------------

def ruleaza(cale_video, linia1_y, linia2_y, distanta_metri, viteza_max, cale_iesire=None, zona_pietoni=None):
    cap = cv2.VideoCapture(cale_video)
    if not cap.isOpened():
        raise SystemExit(f"Nu pot deschide videoclipul: {cale_video}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    scriitor = None
    if cale_iesire:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        scriitor = cv2.VideoWriter(cale_iesire, fourcc, fps, (w, h))

    monitor = MonitorTrecere(linia1_y, linia2_y, distanta_metri, viteza_max, zona_pietoni)

    frame_idx = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        timp_curent = frame_idx / fps
        rezultat = monitor.proceseaza_frame(frame, timp_curent)
        frame = monitor.deseneaza(frame, rezultat)
        if scriitor:
            scriitor.write(frame)
        frame_idx += 1

    cap.release()
    if scriitor:
        scriitor.release()

    print(f"\nProcesate {frame_idx} cadre ({frame_idx/fps:.1f}s video).")
    print(f"Alerte de viteză detectate: {len(monitor.alerte)}")
    for a in monitor.alerte:
        marcaj = "!! " if a["nivel"] == "CRITIC" else "!  "
        context = " — cu pieton lângă trecere" if a["pieton_prezent"] else ""
        print(f"  {marcaj}t={a['timp_s']}s   viteză estimată: {a['viteza_kmh']} km/h{context}")

    return monitor.alerte


# ---------------------------------------------------------------------------
# Generator de clip sintetic — doar pentru a verifica funcțional pipeline-ul
# ---------------------------------------------------------------------------

def genereaza_clip_test(cale_iesire: str, durata_s: int = 6, fps: int = 25):
    """
    Creează un clip artificial: un dreptunghi (\"mașină\") care se apropie
    pe verticală (simulând o cameră montată deasupra benzii, cu fața spre
    traficul care vine), traversând cele două linii de calibrare implicite
    (y=250 și y=400), plus o siluetă simplă (\"pieton\") lângă trecere.
    Servește STRICT la testarea end-to-end a codului — nu simulează o
    scenă stradală reală și nu poate valida acuratețea calibrării.
    """
    w, h = 640, 480
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    scriitor = cv2.VideoWriter(cale_iesire, fourcc, fps, (w, h))

    nr_cadre = durata_s * fps
    for i in range(nr_cadre):
        frame = np.full((h, w, 3), 40, dtype=np.uint8)
        cv2.line(frame, (0, 250), (w, 250), (90, 90, 90), 1)
        cv2.line(frame, (0, 400), (w, 400), (90, 90, 90), 1)

        # mașina "vine" dinspre y=180 spre y=460, traversând ambele linii
        y = int(180 + (460 - 180) * (i / nr_cadre))
        cv2.rectangle(frame, (280, y), (280 + 90, y + 50), (60, 60, 200), -1)

        # un "pieton" staționar lângă trecere, în partea de jos a cadrului
        cv2.rectangle(frame, (150, 400), (172, 462), (200, 200, 60), -1)
        cv2.circle(frame, (161, 392), 11, (200, 200, 60), -1)

        scriitor.write(frame)
    scriitor.release()
    print(f"Clip de test generat: {cale_iesire} ({durata_s}s, {fps} fps)")


def main():
    parser = argparse.ArgumentParser(description="Prototip monitorizare trecere de pietoni (video)")
    parser.add_argument("--video", type=str, help="Calea către fișierul video de analizat")
    parser.add_argument("--linia1", type=int, default=250, help="Coordonata Y a primei linii de calibrare")
    parser.add_argument("--linia2", type=int, default=400, help="Coordonata Y a celei de-a doua linii de calibrare")
    parser.add_argument("--distanta-metri", type=float, default=10.0,
                         help="Distanța reală (metri) dintre cele două linii, măsurată pe teren")
    parser.add_argument("--viteza-max", type=float, default=50.0, help="Prag de alertă, km/h")
    parser.add_argument("--iesire", type=str, default=None, help="Cale pentru videoclipul adnotat (opțional)")
    parser.add_argument("--genereaza-test", type=str, default=None,
                         help="Doar generează un clip sintetic de test la calea dată, apoi iese")
    args = parser.parse_args()

    if args.genereaza_test:
        genereaza_clip_test(args.genereaza_test)
        return

    if not args.video:
        raise SystemExit("Specifică --video <cale> sau --genereaza-test <cale>")

    ruleaza(args.video, args.linia1, args.linia2, args.distanta_metri, args.viteza_max, args.iesire)


if __name__ == "__main__":
    main()
