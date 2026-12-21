"""
Script riproducibile per eseguire i benchmark multi-durata (60s, 600s, 3600s, 7200s)
sulle 4 strategie avanzate con Load Balancing in satRouting (Iridium NEXT, 10 Gbps).

Prerequisito: avviare il microservizio della matrice di traffico sulla porta 8001:
    cd traffic_matrix_generator
    python -m flask --app traffic_matrix_generator_svc run --host=127.0.0.1 --port=8001
"""

import csv
import os
import re
import subprocess
import sys
import time

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_PY = os.path.join(REPO_DIR, "simulator", "main.py")
TLE_FILE = os.path.join("data", "iridium.tle")
OUT_CSV = os.path.join(REPO_DIR, "benchmarks", "post_fix", "benchmark_satrouting_postfix_riassunto.csv")

STRATEGIES = [
    ("4.6",   14, "NODE_DISJOINT_SOURCE_ROUTING_LB_ON_SATURATED_LINK"),
    ("4.6.1", 15, "EDGE_DISJOINT_SOURCE_ROUTING_COST_BALANCING"),
    ("4.7.3",  2, "POSITION_GUESSING_LB_ON_SATURATED_LINK"),
    ("4.7.7",  6, "POSITION_SHARING_PROGRESSIVE_LB"),
]
DURATIONS = [60, 600, 3600, 7200]

FLOW_PAT = re.compile(
    r">> Sent ([0-9.eE+-]+) Gb from (.+?) to (.+?)\n"
    r"\s+Received ([0-9.eE+-]+) Gb from .+?\n"
    r"\s+Lost ([0-9.eE+-]+) Gb from .+?\n"
    r"(?:.*\n)*?"
    r"\s+Totale satelliti con strutture flows occupate: (\d+)\n"
    r"\s+Totale flussi in giro: (\d+)"
)


def parse_log(text: str) -> dict:
    text = text.replace("\r\n", "\n")
    handovers = max(0, len(re.findall(r"Attaching Ground Station ", text)) - 4)
    rows = FLOW_PAT.findall(text)
    tot_s = tot_r = tot_l = 0.0
    inter_s = inter_r = inter_l = 0.0
    max_err = 0.0
    for s, src, dst, r, l, sats, flows in rows:
        s, r, l = float(s), float(r), float(l)
        max_err = max(max_err, abs(s - (r + l)))
        tot_s += s
        tot_r += r
        tot_l += l
        if src.strip().upper() != dst.strip().upper():
            inter_s += s
            inter_r += r
            inter_l += l
    return {
        "handovers": handovers,
        "inter_sent": inter_s,
        "inter_recv": inter_r,
        "inter_lost": inter_l,
        "inter_dr": (inter_r / inter_s * 100.0) if inter_s > 0 else 0.0,
        "glob_dr": (tot_r / tot_s * 100.0) if tot_s > 0 else 0.0,
        "max_err": max_err,
        "final_sats": int(rows[-1][5]) if rows else -1,
        "final_flows": int(rows[-1][6]) if rows else -1,
    }


def main():
    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    fieldnames = [
        "Algoritmo", "Strategia_ID", "Strategia_Nome", "Durata_s",
        "Exit_Code", "T_exec_s", "Speedup", "Handover_GS",
        "DR_Inter_Citta_Perc", "DR_Globale_Perc",
        "Inter_Sent_Gb", "Inter_Recv_Gb", "Inter_Lost_Gb",
        "Max_Errore_Contabile_Gb", "Satelliti_Occupati_Fine", "Flussi_Residui_Fine",
    ]
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=fieldnames).writeheader()

    for alg, sid, sname in STRATEGIES:
        for dur in DURATIONS:
            cmd = [
                sys.executable, MAIN_PY,
                "-s", str(sid), "-d", str(dur), "-t", "10", "-i", "0",
                "--sat-file", TLE_FILE,
            ]
            t0 = time.perf_counter()
            proc = subprocess.run(
                cmd, cwd=REPO_DIR,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            )
            t_exec = time.perf_counter() - t0
            m = parse_log(proc.stdout)
            speedup = dur / t_exec if t_exec > 0 else 0.0
            row = {
                "Algoritmo": alg,
                "Strategia_ID": sid,
                "Strategia_Nome": sname,
                "Durata_s": dur,
                "Exit_Code": proc.returncode,
                "T_exec_s": round(t_exec, 2),
                "Speedup": round(speedup, 2),
                "Handover_GS": m["handovers"],
                "DR_Inter_Citta_Perc": round(m["inter_dr"], 2),
                "DR_Globale_Perc": round(m["glob_dr"], 2),
                "Inter_Sent_Gb": round(m["inter_sent"], 2),
                "Inter_Recv_Gb": round(m["inter_recv"], 2),
                "Inter_Lost_Gb": round(m["inter_lost"], 2),
                "Max_Errore_Contabile_Gb": round(m["max_err"], 6),
                "Satelliti_Occupati_Fine": m["final_sats"],
                "Flussi_Residui_Fine": m["final_flows"],
            }
            with open(OUT_CSV, "a", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=fieldnames).writerow(row)
            print(
                f"[DONE] {alg:5s} (-s {sid:2d}) | {dur:4d}s | T_exec={t_exec:6.2f}s ({speedup:5.1f}x) | "
                f"HO={m['handovers']:2d} | DR_inter={m['inter_dr']:6.2f}% | err={m['max_err']:.6f}",
                flush=True,
            )


if __name__ == "__main__":
    main()
