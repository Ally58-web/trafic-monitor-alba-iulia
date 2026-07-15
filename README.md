# Sistem inteligent de monitorizare a traficului (Python)

Simulare funcțională a unei rețele rutiere urbane, cu:

- **Semafoare adaptive** — durata fazei verzi crește automat pe direcțiile
  aglomerate și scade pe cele fluide.
- **Alerte automate** — mesaje generate când congestia trece de pragurile
  "moderat" (40%) și "congestionat" (75%).
- **Istoric persistent** — toate măsurătorile și alertele se salvează într-o
  bază de date SQLite (`trafic.db`).
- **Dashboard live în terminal** — tabele și bare de congestie actualizate
  în timp real, construite cu `rich`.
- **Raport final** — la finalul unei sesiuni se generează automat un grafic
  PNG (evoluția congestiei + comparație pe artere) și un rezumat text.

## Instalare

```bash
pip install -r requirements.txt
```

## Rulare

```bash
# Sesiune standard: 60 secunde, cu dashboard live
python main.py

# Sesiune mai lungă
python main.py --durata 180

# Fără interfața live (doar loghează evenimentele în consolă)
python main.py --fara-dashboard

# Tick mai rapid (0.5s simulate per pas) — trafic evoluează mai repede
python main.py --interval 0.5

# Rezultate reproductibile (aceeași sămânță aleatoare)
python main.py --seed 42
```

La final, sunt generate:
- `trafic.db` — istoricul complet (interogabil cu orice client SQLite)
- `raport_trafic.png` — graficul sesiunii

## Structura proiectului

```
models.py            Structurile de date: Intersectie, Drum, Alerta
simulation.py         Motorul de simulare + logica adaptivă a semafoarelor
storage.py            Persistență SQLite
dashboard.py          Interfața live în terminal (rich)
report.py             Generare grafic PNG + rezumat text
risc_treceri.py        Clasament de risc pentru treceri de pietoni
monitor_trecere.py     Prototip video: detecție viteză + pietoni (OpenCV)
main.py               Punctul de intrare / interfața de linie de comandă
```

## Clasamentul de risc al trecerilor de pietoni

```bash
python main.py --risc
```

Afișează un clasament (0–100) al trecerilor de pietoni definite în
`risc_treceri.py`, combinând viteza admisă, numărul de benzi, prezența
semaforizării/refugiului și istoricul de accidente. Setul curent include
trecerile de pe Tudor Vladimirescu și Avram Iancu din Alba Iulia, cu
datele publice disponibile la 15.07.2026 — **datele de trafic sunt
estimări**, utile pentru a demonstra conceptul; pentru o evaluare reală
ar trebui completate cu date oficiale de la Primărie / Poliția Rutieră.

Editează lista `TRECERI_EXEMPLU` din `risc_treceri.py` ca să adaugi alte
treceri sau să corectezi valorile cu date reale.

## Prototip video: detecție viteză + pietoni

```bash
# 1. generează un clip sintetic doar ca să testezi că totul rulează
python monitor_trecere.py --genereaza-test test.mp4

# 2. rulează detecția pe un videoclip real, cu calibrare
python monitor_trecere.py --video clip.mp4 \
    --linia1 250 --linia2 400 --distanta-metri 10 \
    --viteza-max 50 --iesire adnotat.mp4
```

`--linia1` / `--linia2` sunt coordonatele Y (în pixeli) ale două linii
orizontale în cadru; `--distanta-metri` e distanța REALĂ dintre ele,
măsurată pe teren. Presupune o cameră montată deasupra benzii, cu fața
spre traficul care se apropie (ca la un radar clasic).

**Limitări importante, de citit înainte de a-l folosi ca argument oficial:**
- Nu e un radar omologat — nu poate fi folosit ca dovadă legală, doar ca
  demonstrație de concept (ex. anexă la o sesizare către autorități).
- Precizia depinde total de calibrare: unghiul camerei, distorsiunea
  lentilei și distanța reală măsurată greșit produc erori mari de viteză.
- Detecția de pietoni folosește un detector HOG generic (nu antrenat pe
  scene stradale reale) — ratează cazuri și poate da alarme false.
- Pentru o soluție robustă e nevoie de: cameră fixă calibrată corect pe
  teren, un model de detecție modern, și validare împreună cu un
  specialist în siguranță rutieră / Poliția Rutieră.

## Extinderi posibile

- Înlocuirea simulării cu date reale, de la senzoare IoT sau un API de trafic
- Înlocuirea detectorului HOG cu un model modern (YOLO etc.) pentru pietoni și vehicule
- Export CSV / dashboard web (Flask/FastAPI) peste aceeași bază SQLite
- Predicție de congestie pe termen scurt (regresie / serii de timp)
- Completarea `risc_treceri.py` cu date oficiale de trafic pentru întregul oraș
