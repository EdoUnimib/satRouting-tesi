# `satRouting` — Analisi Comparativa, Validazione e Fix Handover/Topologia

Repository del lavoro di tesi triennale (Università degli Studi di Milano-Bicocca — Dipartimento di Informatica, Sistemistica e Comunicazione) dedicato all'analisi comparativa di simulatori per il routing nelle reti satellitari LEO e alla risoluzione del bug di handover e aggiornamento topologico nel simulatore event-driven **`satRouting`**.

---

## Struttura della Repository

```text
satRouting/
├── simulator/                     # Codice sorgente Python del simulatore satRouting (versione corretta)
├── traffic_matrix_generator/      # Microservizio Flask per la generazione della matrice di traffico (modello gravitazionale)
├── data/                          # Dati orbitali TLE (Iridium NEXT) e configurazioni
├── scripts/                       # Script di benchmark, estrazione tabelle, profiling CPU/RAM e grafici
│   ├── run_postfix_benchmarks.py  # Runner automatico (60s, 600s, 3600s, 7200s su 4.6, 4.6.1, 4.7.3, 4.7.7)
│   ├── plot_prima_vs_dopo.py      # Generazione grafico comparativo Prima vs Dopo il fix
│   ├── profile_run.py             # Profiling risorse (CPU, RAM media/picco, wall-clock)
│   └── plot_performance_comparison.py
├── benchmarks/
│   ├── pre_fix/                   # CSV e grafici raccolti prima della correzione (+ sottocartella base_algorithms/)
│   └── post_fix/                  # CSV riassuntivo e grafico comparativo dopo la correzione
├── Dockerfile / docker-compose.yml
└── DEPLOYMENT.md
```

### Branch Git disponibili
- **`pre-fix-handover`**: fotografia del simulatore e dei benchmark raccolti *prima* della correzione (commit `062d51a`).
- **`fix/handover-rerouting`** / **`main`**: versione corretta del simulatore con i nuovi benchmark post-fix e la struttura ordinata.
- Diff completo del solo fix sui 6 file del simulatore: [`pre-fix-handover...d3ac0a2`](https://github.com/EdoUnimib/satRouting-tesi/compare/pre-fix-handover...d3ac0a2).

---

## Riepilogo del Fix su Handover e Aggiornamento Topologico

### Problema rilevato (Pre-fix)
Nelle simulazioni su costellazione **Iridium NEXT** (`66` satelliti, passo `dT = 10 s`, 4 Ground Station: *Tokyo, New York, Dar Es Salaam, Buenos Aires*, traffico totale `10 Gbps`), il *delivery rate* sulle 12 tratte inter-città crollava al crescere della durata simulata: dal `~90%` su `10 s`, al `29–44%` su `60 s`, fino all'**`1.6–3.5%`** su `1–2 ore`, accompagnato da incongruenze contabili ($\text{Sent} \neq \text{Received} + \text{Lost}$) e flussi splittati non chiusi nel *source routing*.

Le cause radice individuate erano quattro:
1. **Mancato reinstradamento su variazione di link (`satellite.py`):** ogni cambio di link ISL (`add_link` / `remove_link`) o radio (`_update_gs_link`) chiudeva i flussi attivi marcandoli definitivamente come `LINK_CONGESTED` senza mai riaprirli.
2. **Ordine invertito in `topology_builder()` e reset della banda (`environment.py`, `link.py`):** l'handover (`reattach`) avveniva prima dell'aggiornamento dei link ISL e del grafo `main_graph`; inoltre `main_graph` veniva ricreato con banda piena nominale (`1 Gbps`) invece della banda residua reale.
3. **Instabilità della topologia ISL e disconnessione indiscriminata del `RadioLink` (`environment.py`, `satellite.py`, `link.py`):** `KDTree` costruito in gradi con coppie non ordinate per distanza, assenza del controllo `same_plane` e bug di precedenza sul meridiano $\pm 180^\circ$; inoltre `_update_gs_link()` scollegava tutte le Ground Station coperte a ogni variazione.
4. **Flussi splittati nel *Source Routing* (`ground_station.py`):** `close_outgoing_flow()` falliva sui sotto-flussi splittati (confronto sul solo `rate` intero) e il ricalcolo su link saturo partiva dal nodo intermedio anziché dal satellite di aggancio della sorgente, rompendo la catena di chiusura della `mapping_table` e generando frammenti da `0 Gbps`.

### Intervento applicato (6 file in `simulator/`)
- **Tracciamento dei flussi logici attivi** (`ground_station.py`, `traffic_generator.py`, `header_builder.py`): ogni Ground Station mantiene i propri flussi logici attivi con `rate` originario intero e chiude in modo pulito tutti i frammenti associati allo stesso `flow.id`.
- **Nuova pipeline ordinata a 7 fasi in `topology_builder()`** (`environment.py`):
  1. aggiornamento posizioni orbitali SGP4/Skyfield;
  2. costruzione topologia ISL ordinata per distanza (Haversine entro `5100 km`) con distinzione `same_plane` e gestione ciclica $\pm 180^\circ$;
  3. aggiornamento selettivo dei `RadioLink` (`detach_gs` solo per le GS uscite dal raggio);
  4. handover delle GS sui satelliti operazionali più vicini;
  5. chiusura completa dei flussi interrotti o attualmente in stato *dropped*;
  6. ricostruzione di `main_graph` preservando la banda residua reale dei link;
  7. reinstradamento pulito dei flussi raccolti (valido sia per strategie distribuite sia per *source routing*).

---

## Risultati Sperimentali: Prima vs Dopo il Fix

![Confronto Prima vs Dopo il Fix](benchmarks/post_fix/confronto_prima_vs_dopo_fix.png)

Su tutte e **16 le prove post-fix** (`60 s`, `600 s`, `3600 s`, `7200 s` sulle 4 strategie avanzate con Load Balancing, fino a **83 handover reali** di Ground Station):
- **Errore contabile** $|\text{Sent} - (\text{Received} + \text{Lost})|$: **`0.000000 Gb`** su tutte le 16 coppie;
- **Flussi residui / satelliti occupati a fine simulazione**: **`0`** in ogni run.

| Strategia | Durata | Handover GS | `T_exec` Post-fix (Speedup) | `T_exec` Pre-fix | DR Inter-città **Prima** | DR Inter-città **Dopo** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **4.6** (`-s 14`, Node-Disjoint LB) | 60 s | 0 | `12.85 s` (`4.7×`) | `10.05 s` | `29.10%` | **`97.46%`** |
| **4.6** (`-s 14`, Node-Disjoint LB) | 600 s | 5 | `31.00 s` (`19.4×`) | `44.07 s` | `3.79%` | **`94.73%`** |
| **4.6** (`-s 14`, Node-Disjoint LB) | 3600 s | 39 | `155.25 s` (`23.2×`) | `271.05 s` | `3.64%` | **`94.33%`** |
| **4.6** (`-s 14`, Node-Disjoint LB) | 7200 s | 83 | `311.19 s` (`23.1×`) | `485.50 s` | `3.49%` | **`92.39%`** |
| **4.6.1** (`-s 15`, Edge-Disjoint Cost) | 60 s | 0 | `12.63 s` (`4.7×`) | — | n.d. *(30 s: `57.2%`)* | **`97.30%`** |
| **4.6.1** (`-s 15`, Edge-Disjoint Cost) | 600 s | 5 | `29.60 s` (`20.3×`) | `46.19 s` | `2.48%` | **`97.38%`** |
| **4.6.1** (`-s 15`, Edge-Disjoint Cost) | 3600 s | 39 | `149.40 s` (`24.1×`) | `245.87 s` | `1.64%` | **`95.97%`** |
| **4.6.1** (`-s 15`, Edge-Disjoint Cost) | 7200 s | 83 | `308.67 s` (`23.3×`) | `408.01 s` | n.d. *(log troncato)* | **`92.94%`** |
| **4.7.3** (`-s 2`, Position Guessing LB) | 60 s | 0 | `8.60 s` (`7.0×`) | — | n.d. *(30 s: `64.6%`)* | **`99.16%`** |
| **4.7.3** (`-s 2`, Position Guessing LB) | 600 s | 5 | `30.31 s` (`19.8×`) | `45.47 s` | `4.25%` | **`96.80%`** |
| **4.7.3** (`-s 2`, Position Guessing LB) | 3600 s | 39 | `146.54 s` (`24.6×`) | `242.07 s` | `2.56%` | **`94.79%`** |
| **4.7.3** (`-s 2`, Position Guessing LB) | 7200 s | 83 | `289.36 s` (`24.9×`) | `478.73 s` | n.d. | **`93.94%`** |
| **4.7.7** (`-s 6`, Progressive LB) | 60 s | 0 | `8.46 s` (`7.1×`) | `15.17 s` | `43.87%` | **`98.64%`** |
| **4.7.7** (`-s 6`, Progressive LB) | 600 s | 5 | `28.33 s` (`21.2×`) | `44.47 s` | `11.82%` | **`97.27%`** |
| **4.7.7** (`-s 6`, Progressive LB) | 3600 s | 39 | `140.19 s` (`25.7×`) | `233.08 s` | `3.41%` | **`97.10%`** |
| **4.7.7** (`-s 6`, Progressive LB) | 7200 s | 83 | `271.44 s` (`26.5×`) | `463.77 s` | `2.35%` | **`96.21%`** |

I dati completi sono salvati in [`benchmarks/post_fix/benchmark_satrouting_postfix_riassunto.csv`](benchmarks/post_fix/benchmark_satrouting_postfix_riassunto.csv).

---

## Come Eseguire una Simulazione

### 1. Avvia il microservizio della matrice di traffico *(terminale 1)*
```bash
cd traffic_matrix_generator
python -m flask --app traffic_matrix_generator_svc run --host=127.0.0.1 --port=8001
```

### 2. Lancia il simulatore *(terminale 2)*
```bash
# Esempio: Strategia 4.7.7 (-s 6), 60 secondi, traffico 10 Gbps, Iridium NEXT (TLE)
python simulator/main.py -s 6 -d 60 -t 10 -i 0 --sat-file data/iridium.tle
```

Strategie principali:
- `-s 14` → **4.6** (`NODE_DISJOINT_SOURCE_ROUTING_LB_ON_SATURATED_LINK`)
- `-s 15` → **4.6.1** (`EDGE_DISJOINT_SOURCE_ROUTING_COST_BALANCING`)
- `-s 2` → **4.7.3** (`POSITION_GUESSING_LB_ON_SATURATED_LINK`)
- `-s 6` → **4.7.7** (`POSITION_SHARING_PROGRESSIVE_LB`)

### 3. Rieseguire tutti i 16 benchmark post-fix
Con il microservizio attivo sulla porta `8001`:
```bash
python scripts/run_postfix_benchmarks.py
python scripts/plot_prima_vs_dopo.py
```
