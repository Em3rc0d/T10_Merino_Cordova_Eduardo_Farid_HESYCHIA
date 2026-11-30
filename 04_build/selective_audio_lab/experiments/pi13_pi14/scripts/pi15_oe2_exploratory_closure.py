#!/usr/bin/env python3
from __future__ import annotations
import csv, hashlib, json, math
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[5]
EVID = ROOT / "05_evidence" / "m4_sci_real_2026-10-27" / "test_replication"
RECEIPT = ROOT / "05_evidence" / "m4_sci_real_2026-10-27" / "replication_receipt.json"
SELECTION = ROOT / "04_build" / "selective_audio_lab" / "models" / "m4_sci_real_candidate_v1" / "selection.json"
CHECKPOINT = ROOT / "04_build" / "selective_audio_lab" / "models" / "m4_sci_real_candidate_v1" / "selected" / "candidate.pt"
OUT = ROOT / "05_evidence" / "oe2_exploratory_closure_2026-11-30"
PROTOCOL = ROOT / "docs" / "OE2_EXPLORATORY_CLOSURE_PROTOCOL_2026-11-30.md"

METHODS = {
    "DSP": ("causal_minimum_statistics", None),
    "CNN": ("cnn_temporal_composite_class", "61"),
    "ORACLE": ("oracle_IRM_privileged", None),
}
SEED = 20261130
NBOOT = 10000

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024), b""):
            h.update(b)
    return h.hexdigest()

def as_bool(x: str) -> bool:
    return x.strip().lower() == "true"

def as_float(x: str):
    x=x.strip()
    return None if x=="" else float(x)

def q(values):
    a=np.asarray([v for v in values if v is not None and math.isfinite(v)], dtype=float)
    if not len(a): return None
    return {
        "n": int(len(a)), "mean": float(a.mean()), "median": float(np.median(a)),
        "q1": float(np.percentile(a,25)), "q3": float(np.percentile(a,75)),
        "min": float(a.min()), "max": float(a.max())
    }

def cluster_bootstrap(diffs, groups, seed=SEED, n_boot=NBOOT):
    vals=np.asarray(diffs,dtype=float)
    gr=np.asarray(groups,dtype=object)
    uniq=np.array(sorted(set(gr.tolist())),dtype=object)
    if len(uniq)<2:
        raise ValueError("Need >=2 groups for cluster bootstrap")
    means={g: float(vals[gr==g].mean()) for g in uniq}
    observed=float(np.mean(list(means.values())))
    rng=np.random.default_rng(seed)
    boots=np.empty(n_boot,dtype=float)
    for i in range(n_boot):
        sampled=rng.choice(uniq,size=len(uniq),replace=True)
        boots[i]=float(np.mean([means[g] for g in sampled]))
    lo,hi=np.percentile(boots,[2.5,97.5])
    return {"group_mean":observed,"ci95_percentile":[float(lo),float(hi)],
            "groups":int(len(uniq)),"scenes":int(len(vals)),
            "bootstrap_replicates":n_boot,"seed":seed}

def main():
    receipt=json.loads(RECEIPT.read_text(encoding="utf-8"))
    sel=json.loads(SELECTION.read_text(encoding="utf-8"))
    src=EVID/"per_scene.csv"
    expected=receipt["artifacts"]["per_scene.csv"]
    actual=sha256(src)
    if actual != expected:
        raise SystemExit(f"BLOCKED per_scene hash mismatch {actual} != {expected}")
    if sel.get("seed") != 61 or sel.get("source_run") != "seed61" or sel.get("test_used_for_selection") is not False:
        raise SystemExit("BLOCKED selection.json does not preserve seed61 validation-only selection")
    cp_sha=sha256(CHECKPOINT)
    if cp_sha != sel["checkpoint_sha256"]:
        raise SystemExit("BLOCKED checkpoint SHA mismatch")

    rows=list(csv.DictReader(src.open(newline="",encoding="utf-8-sig")))
    selected={}
    for r in rows:
        if not (as_bool(r["target_present"]) and as_bool(r["speech_present"]) and not as_bool(r["alert_present"])):
            continue
        for label,(method,seed) in METHODS.items():
            if r["method"]==method and (seed is None or r["seed"]==seed):
                key=(r["scene_id"],label)
                if key in selected:
                    raise SystemExit(f"BLOCKED duplicate {key}")
                selected[key]=r

    scene_ids=sorted({sid for sid,_ in selected})
    if len(scene_ids)!=48:
        raise SystemExit(f"BLOCKED expected 48 eligible scenes, got {len(scene_ids)}")
    outrows=[]
    for sid in scene_ids:
        trio=[]
        for label in ("DSP","CNN","ORACLE"):
            key=(sid,label)
            if key not in selected: raise SystemExit(f"BLOCKED missing {label} for {sid}")
            trio.append(selected[key])
        hashes={r["mixture_pcm_sha256"] for r in trio}
        if len(hashes)!=1: raise SystemExit(f"BLOCKED mixture mismatch {sid}")
        for label,r in zip(("DSP","CNN","ORACLE"),trio):
            outrows.append({
                "scene_id":sid,"method":label,"source_method":r["method"],"seed":r["seed"],
                "target_class":r["target_class"],"target_group":r["target_group"],
                "speaker_group":r["speaker_group"],"mixture_pcm_sha256":r["mixture_pcm_sha256"],
                "A_target_db":as_float(r["A_target_db"]),"A_protected_db":as_float(r["A_protected_db"]),
                "SI_SDRi_protected_db":as_float(r["SI_SDRi_protected_db"]),
                "STOI_input":as_float(r["STOI_input"]),"STOI_output":as_float(r["STOI_output"]),
                "STOI_delta":as_float(r["STOI_delta"]),
                "target_ok":r["target_ok"],"protected_ok":r["protected_ok"],"both_ok":r["both_ok"],
            })

    OUT.mkdir(parents=True,exist_ok=False)
    fields=list(outrows[0].keys())
    with (OUT/"oe2_by_scene.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n"); w.writeheader(); w.writerows(outrows)

    summary={}
    for label in ("DSP","CNN","ORACLE"):
        rr=[r for r in outrows if r["method"]==label]
        summary[label]={
            "scenes":len(rr),
            "A_target_db":q([r["A_target_db"] for r in rr]),
            "A_protected_db":q([r["A_protected_db"] for r in rr]),
            "SI_SDRi_protected_db":q([r["SI_SDRi_protected_db"] for r in rr]),
            "STOI_delta":q([r["STOI_delta"] for r in rr]),
            "target_ok":sum(str(r["target_ok"]).lower()=="true" for r in rr),
            "protected_ok":sum(str(r["protected_ok"]).lower()=="true" for r in rr),
            "both_ok":sum(str(r["both_ok"]).lower()=="true" for r in rr),
        }

    by={(r["scene_id"],r["method"]):r for r in outrows}
    cnn_dsp={}
    for metric,group_field in (("A_target_db","target_group"),("A_protected_db","speaker_group"),("SI_SDRi_protected_db","speaker_group"),("STOI_delta","speaker_group")):
        diffs=[]; groups=[]
        for sid in scene_ids:
            c=by[(sid,"CNN")][metric]; d=by[(sid,"DSP")][metric]
            if c is None or d is None: continue
            diffs.append(c-d); groups.append(by[(sid,"CNN")][group_field])
        cnn_dsp[metric]=cluster_bootstrap(diffs,groups)
        cnn_dsp[metric]["scene_difference_summary"]=q(diffs)

    oracle_gap={}
    for metric in ("A_target_db","A_protected_db","SI_SDRi_protected_db","STOI_delta"):
        vals=[]
        for sid in scene_ids:
            c=by[(sid,"CNN")][metric]; o=by[(sid,"ORACLE")][metric]
            if c is not None and o is not None: vals.append(c-o)
        oracle_gap[metric]=q(vals)

    result={
        "schema":"hesychia.oe2-exploratory-closure.v1",
        "status":"CLOSED_EXPLORATORY_REPRODUCIBLE",
        "confirmatory":False,
        "fresh_heldout_test":False,
        "training_or_tuning_performed":False,
        "model_selection_repeated":False,
        "scene_count":len(scene_ids),
        "methods":["DSP","CNN","ORACLE"],
        "thresholds":{"A_target_min_db":6.0,"A_protected_max_db":1.0},
        "summary":summary,
        "cnn_vs_dsp_exploratory":cnn_dsp,
        "cnn_minus_oracle_descriptive":oracle_gap,
        "metric_availability":{
            "A_target_db":"AVAILABLE_HISTORICAL_ROW_LEVEL",
            "A_protected_db":"AVAILABLE_HISTORICAL_ROW_LEVEL",
            "SI_SDRi_protected_db":"AVAILABLE_HISTORICAL_ROW_LEVEL",
            "STOI":"AVAILABLE_HISTORICAL_ROW_LEVEL",
            "SNR":"NOT_AVAILABLE_IN_PRESERVED_ROW_LEVEL_ARTIFACT",
            "PESQ":"NOT_AVAILABLE_IN_PRESERVED_ROW_LEVEL_ARTIFACT"
        },
        "provenance":{
            "source_per_scene_sha256":actual,
            "checkpoint_sha256":cp_sha,
            "selection_json_sha256":sha256(SELECTION),
            "freeze_test_sha256":sha256(ROOT/"05_evidence"/"m4_sci_real_2026-10-27"/"freeze_test.json"),
            "replication_receipt_sha256":sha256(RECEIPT),
            "protocol_sha256":sha256(PROTOCOL)
        },
        "interpretation_limits":[
            "Retrospective/exploratory analysis of an already exposed historical test.",
            "Bootstrap intervals are descriptive/exploratory, not confirmatory inference.",
            "Oracle IRM is a privileged-reference method and is not part of the CNN-vs-DSP hypothesis.",
            "No clinical efficacy, physical ANC, or end-to-end latency claim follows from OE2."
        ]
    }
    (OUT/"oe2_summary.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (OUT/"metric_availability.json").write_text(json.dumps(result["metric_availability"],indent=2)+"\n",encoding="utf-8")
    receipt_out={
        "status":"PASS","checks":{
            "per_scene_sha256":True,"checkpoint_sha256":True,"seed61_validation_selection":True,
            "eligible_scene_count_48":True,"three_methods_per_scene":True,"identical_mixture_hash_per_scene":True,
            "no_training_or_tuning":True
        },
        "outputs":{"oe2_by_scene.csv":sha256(OUT/"oe2_by_scene.csv"),"oe2_summary.json":sha256(OUT/"oe2_summary.json")},
    }
    (OUT/"validation_receipt.json").write_text(json.dumps(receipt_out,indent=2)+"\n",encoding="utf-8")

    readme=f"""# OE2 — cierre exploratorio reproducible

Estado: **CLOSED_EXPLORATORY_REPRODUCIBLE**.

Este expediente reanaliza evidencia histórica ya expuesta; no abre un nuevo test ni repite entrenamiento o selección.

## Resultado principal

| Método | Mediana A_target (dB) | Mediana A_protected (dB) | Cumplimiento conjunto |
|---|---:|---:|---:|
| DSP | {summary['DSP']['A_target_db']['median']:.3f} | {summary['DSP']['A_protected_db']['median']:.3f} | {summary['DSP']['both_ok']}/48 |
| CNN seed61 | {summary['CNN']['A_target_db']['median']:.3f} | {summary['CNN']['A_protected_db']['median']:.3f} | {summary['CNN']['both_ok']}/48 |
| Oracle IRM | {summary['ORACLE']['A_target_db']['median']:.3f} | {summary['ORACLE']['A_protected_db']['median']:.3f} | {summary['ORACLE']['both_ok']}/48 |

La CNN muestra mayor atenuación del objetivo que el DSP en esta evaluación histórica, pero no satisface conjuntamente los criterios predefinidos. El Oracle se conserva como referencia privilegiada y evidencia margen de mejora del estimador aprendido.

SNR y PESQ no estaban preservados a nivel fila en el artefacto histórico y no se fabricaron ni sustituyeron por otras métricas.
"""
    (OUT/"README.md").write_text(readme,encoding="utf-8")
    print(json.dumps({"status":result["status"],"scene_count":48,"summary":summary,"cnn_vs_dsp":cnn_dsp},ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
