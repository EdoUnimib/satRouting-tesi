import re
import csv

DURATIONS = [10, 60, 600, 1800, 3600, 7200]
COL_LABELS = ["10s", "60s", "10m", "30m", "60m", "120m"]


def read_log(path):
    raw = open(path, "rb").read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8", errors="ignore")


def parse_log(path):
    txt = read_log(path)
    pattern = r">> Sent ([0-9.eE+-]+) Gb from (.+?) to (.+?)\r?\n\s+Received ([0-9.eE+-]+) Gb"
    data = {}
    for s, src, dst, r in re.findall(pattern, txt):
        key = (src.strip(), dst.strip())
        sent = float(s)
        recv = float(r)
        lost = max(0.0, sent - recv)
        data[key] = (sent, recv, lost)
    return data


def main():
    parsed = {d: parse_log(f"log_4.7.7_{d}s.txt") for d in DURATIONS}
    pairs = list(parsed[7200].keys())

    # Metti prima le 12 inter-citta' e poi le 4 locali
    inter_pairs = [p for p in pairs if p[0] != p[1]]
    local_pairs = [p for p in pairs if p[0] == p[1]]
    ordered_pairs = inter_pairs + local_pairs

    fieldnames = [
        "Tratta", "Sorgente", "Destinazione",
        "Delivery_Rate_10s", "Delivery_Rate_60s", "Delivery_Rate_10m",
        "Delivery_Rate_30m", "Delivery_Rate_60m", "Delivery_Rate_120m",
        "Dati_Inviati_120m_Gb", "Dati_Ricevuti_120m_Gb", "Dati_Persi_120m_Gb",
    ]

    rows = []
    for src, dst in ordered_pairs:
        s120, r120, l120 = parsed[7200][(src, dst)]
        tag = " (Locale)" if src == dst else ""
        row = {
            "Tratta": f"{src.title()} -> {dst.title()}{tag}",
            "Sorgente": src,
            "Destinazione": dst,
            "Dati_Inviati_120m_Gb": f"{s120:.2f}",
            "Dati_Ricevuti_120m_Gb": f"{r120:.2f}",
            "Dati_Persi_120m_Gb": f"{l120:.2f}",
        }
        for d, lbl in zip(DURATIONS, COL_LABELS):
            sd, rd, _ = parsed[d][(src, dst)]
            pct = (rd / sd * 100) if sd > 0 else 100.0
            row[f"Delivery_Rate_{lbl}"] = f"{pct:.2f}%"
        rows.append(row)

    # Righe totali (12 inter-citta' e 16 complessive)
    for label, subset in [("TOTALE INTER-CITTA (12)", inter_pairs), ("TOTALE GLOBALE (16)", ordered_pairs)]:
        tot_s120 = sum(parsed[7200][p][0] for p in subset)
        tot_r120 = sum(parsed[7200][p][1] for p in subset)
        tot_row = {
            "Tratta": label,
            "Sorgente": "TUTTE",
            "Destinazione": "TUTTE",
            "Dati_Inviati_120m_Gb": f"{tot_s120:.2f}",
            "Dati_Ricevuti_120m_Gb": f"{tot_r120:.2f}",
            "Dati_Persi_120m_Gb": f"{max(0.0, tot_s120 - tot_r120):.2f}",
        }
        for d, lbl in zip(DURATIONS, COL_LABELS):
            sd = sum(parsed[d][p][0] for p in subset)
            rd = sum(parsed[d][p][1] for p in subset)
            pct = (rd / sd * 100) if sd > 0 else 100.0
            tot_row[f"Delivery_Rate_{lbl}"] = f"{pct:.2f}%"
        rows.append(tot_row)

    out_csv = "benchmark_satrouting_4.7.7_riassunto.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        f.write("# ====================================================================================================\n")
        f.write("# BENCHMARK SATROUTING - STRATEGIA 4.7.7 (POSITION_SHARING_PROGRESSIVE_LB | -s 6)\n")
        f.write("# COSTELLAZIONE: IRIDIUM NEXT (TLE 80 SATS) | TRAFFICO: 10 Gbps\n")
        f.write("# ====================================================================================================\n")
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print(f"[SALVATO] {out_csv}")


if __name__ == "__main__":
    main()