"""Generare raport final: grafic PNG + rezumat text, pe baza datelor din SQLite."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from storage import BazaDeDate


def genereaza_raport(db: BazaDeDate, cale_png: str = "raport_trafic.png"):
    serie = db.serie_congestie_medie_globala()
    pe_drum = db.congestie_medie_pe_drum()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    fig.patch.set_facecolor("#12151A")

    for ax in (ax1, ax2):
        ax.set_facecolor("#12151A")
        ax.tick_params(colors="#AAB2C0")
        for spine in ax.spines.values():
            spine.set_color("#3A4150")
        ax.title.set_color("#ECEFF4")
        ax.xaxis.label.set_color("#AAB2C0")
        ax.yaxis.label.set_color("#AAB2C0")

    if serie:
        timpi = list(range(len(serie)))
        valori = [round(s[1] * 100, 1) for s in serie]
        ax1.plot(timpi, valori, color="#5B8CFF", linewidth=2)
        ax1.fill_between(timpi, valori, color="#5B8CFF", alpha=0.12)
        ax1.set_title("Evoluția congestiei medii")
        ax1.set_xlabel("Eșantion")
        ax1.set_ylabel("Congestie (%)")
        ax1.set_ylim(0, 100)

    if pe_drum:
        nume = [row[0].split(" \u2192 ")[-1] for row in pe_drum]
        medii = [round(row[1] * 100, 1) for row in pe_drum]
        culori = ["#E5525C" if m > 75 else "#F0A93B" if m > 40 else "#3FCB8C" for m in medii]
        ax2.barh(nume, medii, color=culori)
        ax2.set_title("Congestie medie pe arteră")
        ax2.set_xlabel("Congestie (%)")
        ax2.set_xlim(0, 100)
        ax2.invert_yaxis()

    plt.tight_layout()
    plt.savefig(cale_png, dpi=140, facecolor=fig.get_facecolor())
    plt.close(fig)
    return cale_png


def tipareste_rezumat(db: BazaDeDate):
    pe_drum = db.congestie_medie_pe_drum()
    nr_alerte = db.numar_alerte()
    nr_masuratori = db.numar_masuratori()

    print("\n" + "=" * 56)
    print("  REZUMATUL SESIUNII DE MONITORIZARE")
    print("=" * 56)
    print(f"  Măsurători înregistrate : {nr_masuratori}")
    print(f"  Alerte emise            : {nr_alerte}")
    print("-" * 56)
    print("  Congestie medie / maximă pe arteră:")
    for nume, medie, maxim in pe_drum:
        print(f"    {nume:<45} {medie*100:5.1f}% / {maxim*100:5.1f}%")
    print("=" * 56 + "\n")
