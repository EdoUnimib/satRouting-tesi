"""
Genera il grafico comparativo Prima vs Dopo il fix di handover e topologia in satRouting
(Delivery Rate Inter-città su 60s -> 7200s + Tempo Reale di Esecuzione su 7200s).
"""

import os
import numpy as np
import matplotlib.pyplot as plt

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PNG = os.path.join(REPO_DIR, "benchmarks", "post_fix", "confronto_prima_vs_dopo_fix.png")

DUR_LABELS = ["60 s\n(1 min)", "600 s\n(10 min)", "3600 s\n(1 h)", "7200 s\n(2 h)"]
x_dur = np.arange(len(DUR_LABELS))

# Delivery Rate Inter-citta' (%) — Post-fix (dati verificati da benchmark_satrouting_postfix_riassunto.csv)
DR_POST = {
    "4.7.7 (Post-fix)": ([98.64, 97.27, 97.10, 96.21], "#2F855A", "o"),
    "4.7.3 (Post-fix)": ([99.16, 96.80, 94.79, 93.94], "#2B6CB0", "s"),
    "4.6.1 (Post-fix)": ([97.30, 97.38, 95.97, 92.94], "#D69E2E", "^"),
    "4.6   (Post-fix)": ([97.46, 94.73, 94.33, 92.39], "#805AD5", "D"),
}

# Delivery Rate Inter-citta' (%) — Pre-fix (valori misurati nei log pre-fix)
DR_PRE = {
    "4.7.7 (Pre-fix)":  ([43.87, 11.82,  3.41,  2.35], "#E53E3E", "o"),
    "4.6   (Pre-fix)":  ([29.10,  3.79,  3.64,  3.49], "#C53030", "D"),
}

# Tempo Reale Wall-Clock T_exec su 7200 s (2 ore) — Prima vs Dopo il fix [secondi]
ALGS = ["4.6\n(Node-Disjoint)", "4.6.1\n(Cost Bal.)", "4.7.3\n(Pos. Guess. LB)", "4.7.7\n(Prog. LB)"]
T_PRE_2H  = np.array([485.50, 408.01, 478.73, 463.77])
T_POST_2H = np.array([311.19, 308.67, 289.36, 271.44])

plt.rcParams["font.family"] = "DejaVu Sans"
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15.5, 5.8), dpi=300)

# ------------------------------------------------------------------------------
# PANNELLO 1: Delivery Rate Inter-citta' Prima vs Dopo (60s -> 7200s)
# ------------------------------------------------------------------------------
for label, (vals, color, marker) in DR_POST.items():
    ax1.plot(x_dur, vals, label=label, color=color, marker=marker, linewidth=2.3, markersize=6.5, zorder=4)

for label, (vals, color, marker) in DR_PRE.items():
    ax1.plot(x_dur, vals, label=label, color=color, marker=marker, linestyle="--", linewidth=2.0, markersize=6.0, alpha=0.85, zorder=3)

ax1.fill_between(x_dur, 0, 15, color="#FED7D7", alpha=0.25, zorder=1)
ax1.annotate("Post-fix: 92.4% – 96.2%\n(anche dopo 83 handover)",
             xy=(3, 94.0), xytext=(1.55, 76),
             arrowprops=dict(arrowstyle="->", color="#2F855A", lw=1.4),
             fontsize=8.8, fontweight="bold", color="#22543D",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="#F0FFF4", edgecolor="#9AE6B4"))

ax1.annotate("Pre-fix: crollo al 2.3% – 3.5%",
             xy=(3, 3.0), xytext=(1.45, 22),
             arrowprops=dict(arrowstyle="->", color="#C53030", lw=1.4),
             fontsize=8.8, fontweight="bold", color="#9B2C2C",
             bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFF5F5", edgecolor="#FEB2B2"))

ax1.set_title("Delivery Rate Inter-città: Prima vs Dopo il Fix", fontsize=12, fontweight="bold", pad=10)
ax1.set_xlabel("Durata Simulata (Iridium NEXT, dT = 10 s)", fontsize=10, fontweight="bold")
ax1.set_ylabel("Delivery Rate Inter-città (%)", fontsize=10, fontweight="bold")
ax1.set_xticks(x_dur)
ax1.set_xticklabels(DUR_LABELS, fontsize=9.2, fontweight="bold")
ax1.set_ylim(-2, 106)
ax1.grid(True, linestyle=":", alpha=0.6)
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)
ax1.legend(loc="center left", bbox_to_anchor=(0.01, 0.64), frameon=True, fontsize=8.3, ncol=1, facecolor="white", framealpha=0.95)

# ------------------------------------------------------------------------------
# PANNELLO 2: Tempo di esecuzione T_exec su 2 ore (7200 s) — Prima vs Dopo
# ------------------------------------------------------------------------------
x_alg = np.arange(len(ALGS))
w = 0.36
b1 = ax2.bar(x_alg - w / 2, T_PRE_2H,  w, label="Pre-fix (s)",  color="#E53E3E", alpha=0.82, edgecolor="black")
b2 = ax2.bar(x_alg + w / 2, T_POST_2H, w, label="Post-fix (s)", color="#2B6CB0", alpha=0.92, edgecolor="black")

for r_pre, r_post in zip(b1, b2):
    h1, h2 = r_pre.get_height(), r_post.get_height()
    pct = (h2 - h1) / h1 * 100.0
    ax2.text(r_pre.get_x() + r_pre.get_width() / 2, h1 + 8, f"{h1:.0f} s",
             ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#9B2C2C")
    ax2.text(r_post.get_x() + r_post.get_width() / 2, h2 + 8, f"{h2:.0f} s\n({pct:.0f}%)",
             ha="center", va="bottom", fontsize=8.5, fontweight="bold", color="#1A365D")

ax2.set_title("Tempo Reale di Esecuzione su 2 Ore (7200 s)", fontsize=12, fontweight="bold", pad=10)
ax2.set_xlabel("Strategia di Routing", fontsize=10, fontweight="bold")
ax2.set_ylabel("Tempo Reale Wall-Clock T_exec (secondi)", fontsize=10, fontweight="bold")
ax2.set_xticks(x_alg)
ax2.set_xticklabels(ALGS, fontsize=9.0, fontweight="bold")
ax2.set_ylim(0, 565)
ax2.grid(True, axis="y", linestyle=":", alpha=0.6)
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)
ax2.legend(loc="upper right", frameon=True, fontsize=9.0)

fig.suptitle("satRouting — Impatto del Fix su Handover e Aggiornamento Topologico (Iridium NEXT, 10 Gbps)",
             fontsize=13, fontweight="bold", y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.93])
os.makedirs(os.path.dirname(OUT_PNG), exist_ok=True)
plt.savefig(OUT_PNG, dpi=300, bbox_inches="tight", facecolor="white")
plt.close(fig)
print(f"[SALVATO] {OUT_PNG}")
