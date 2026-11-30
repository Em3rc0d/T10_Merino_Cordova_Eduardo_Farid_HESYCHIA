from pathlib import Path
import csv
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[5]
OUT=ROOT/"05_evidence"/"oe2_exploratory_closure_2026-11-30"
rows=list(csv.DictReader((OUT/"oe2_by_scene.csv").open(encoding="utf-8")))
methods=["DSP","CNN","ORACLE"]
data={m:[r for r in rows if r["method"]==m] for m in methods}
figdir=OUT/"figures"
figdir.mkdir(exist_ok=True)

# Boxplot target attenuation
plt.figure(figsize=(7,5))
plt.boxplot([[float(r["A_target_db"]) for r in data[m]] for m in methods], tick_labels=methods)
plt.axhline(6.0, linestyle="--")
plt.ylabel("A_target (dB)")
plt.title("OE2: atenuación del objetivo por método")
plt.tight_layout()
plt.savefig(figdir/"target_attenuation.png", dpi=180)
plt.close()

# Boxplot protected attenuation
plt.figure(figsize=(7,5))
plt.boxplot([[float(r["A_protected_db"]) for r in data[m]] for m in methods], tick_labels=methods)
plt.axhline(1.0, linestyle="--")
plt.ylabel("A_protected (dB)")
plt.title("OE2: pérdida de señal protegida por método")
plt.tight_layout()
plt.savefig(figdir/"protected_attenuation.png", dpi=180)
plt.close()

# Tradeoff scatter
plt.figure(figsize=(7,5))
for m in methods:
    plt.scatter([float(r["A_protected_db"]) for r in data[m]],[float(r["A_target_db"]) for r in data[m]],label=m,alpha=0.7)
plt.axvline(1.0, linestyle="--")
plt.axhline(6.0, linestyle="--")
plt.xlabel("A_protected (dB)")
plt.ylabel("A_target (dB)")
plt.title("OE2: compromiso selectividad objetivo/protegida")
plt.legend()
plt.tight_layout()
plt.savefig(figdir/"selectivity_tradeoff.png", dpi=180)
plt.close()

# Joint success bars
passes=[]
for m in methods:
    passes.append(sum(r["both_ok"].strip().lower()=="true" for r in data[m]))
plt.figure(figsize=(7,5))
plt.bar(methods,passes)
plt.ylim(0,48)
plt.ylabel("Escenas que cumplen ambos criterios (de 48)")
plt.title("OE2: cumplimiento conjunto por método")
plt.tight_layout()
plt.savefig(figdir/"joint_success.png", dpi=180)
plt.close()
print("FIGURES_OK", [p.name for p in sorted(figdir.iterdir())])
