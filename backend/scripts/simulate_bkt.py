"""
Simulation study of the BKT engine with SYNTHETIC learners.

This is a model check, not evidence about real students. Learners are generated from a known
hidden-state process, so we can ask: given only the answers, how well does the engine's mastery
estimate (a) predict the next answer and (b) recover the true knowledge state, compared with a
simple running-percentage baseline?

Run from backend/:   python -m scripts.simulate_bkt
Writes: simulation_results.md  (tables to paste into Chapter 5, with the settings used)
"""
import numpy as np

from app.services.bkt_engine import DEFAULT_P_GUESS, DEFAULT_P_INIT, DEFAULT_P_SLIP, DEFAULT_P_TRANSIT

N_STUDENTS = 500
N_TOPICS = 6
N_ATTEMPTS = 8        # answers per topic per student (diagnostic + a few practice questions)
SEED = 2026


def auc(y, s):
    y = np.asarray(y); s = np.asarray(s)
    order = np.argsort(s, kind="mergesort"); ranks = np.empty(len(s)); 
    # average ranks for ties
    sorted_s = s[order]; i = 0; r = np.empty(len(s))
    while i < len(s):
        j = i
        while j + 1 < len(s) and sorted_s[j + 1] == sorted_s[i]:
            j += 1
        r[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def simulate(true_init, true_T, true_G, true_S, rng):
    """Return per-attempt records: (bkt_pred, base_pred, outcome, true_known_at_attempt) and final true state."""
    rows, finals = [], []
    for _ in range(N_STUDENTS):
        for _ in range(N_TOPICS):
            known = rng.random() < true_init
            p = DEFAULT_P_INIT
            correct_n = 0
            for t in range(N_ATTEMPTS):
                p_correct_bkt = p * (1 - DEFAULT_P_SLIP) + (1 - p) * DEFAULT_P_GUESS
                base = (correct_n + 1) / (t + 2)            # smoothed running proportion
                ok = rng.random() < ((1 - true_S) if known else true_G)
                if t >= 1:                                   # need at least one prior answer
                    rows.append((p_correct_bkt, base, int(ok)))
                # BKT update (same equations as the engine)
                if ok:
                    post = p * (1 - DEFAULT_P_SLIP) / (p * (1 - DEFAULT_P_SLIP) + (1 - p) * DEFAULT_P_GUESS)
                else:
                    post = p * DEFAULT_P_SLIP / (p * DEFAULT_P_SLIP + (1 - p) * (1 - DEFAULT_P_GUESS))
                p = post + (1 - post) * DEFAULT_P_TRANSIT
                correct_n += int(ok)
                if not known and rng.random() < true_T:
                    known = True
            finals.append((p, (correct_n + 1) / (N_ATTEMPTS + 2), int(known)))
    return np.array(rows), np.array(finals)


def metrics(rows, finals):
    y = rows[:, 2]
    out = {}
    for name, col in (("BKT", 0), ("Running % (baseline)", 1)):
        s = rows[:, col]
        sc = np.clip(s, 1e-6, 1 - 1e-6)
        out[name] = {
            "AUC": auc(y, s),
            "RMSE": float(np.sqrt(np.mean((s - y) ** 2))),
            "LogLoss": float(-np.mean(y * np.log(sc) + (1 - y) * np.log(1 - sc))),
            "Accuracy@0.5": float(np.mean((s >= 0.5) == (y == 1))),
        }
    truth = finals[:, 2]
    for name, col in (("BKT", 0), ("Running % (baseline)", 1)):
        out[name]["Mastery detection accuracy (>=0.70)"] = float(np.mean((finals[:, col] >= 0.70) == (truth == 1)))
    return out


SCENARIOS = {
    "A. Engine parameters match the learners": dict(true_init=0.20, true_T=0.15, true_G=0.25, true_S=0.10),
    "B. Learners slip and guess more, learn slower": dict(true_init=0.30, true_T=0.08, true_G=0.30, true_S=0.20),
    "C. Learners know more at the start, learn faster": dict(true_init=0.40, true_T=0.25, true_G=0.20, true_S=0.05),
}


def main():
    lines = ["# BKT simulation results (synthetic learners)\n",
             f"Settings: {N_STUDENTS} students x {N_TOPICS} topics x {N_ATTEMPTS} answers per topic, seed {SEED}. "
             f"Engine parameters: P(L0)={DEFAULT_P_INIT}, P(T)={DEFAULT_P_TRANSIT}, P(G)={DEFAULT_P_GUESS}, P(S)={DEFAULT_P_SLIP}.",
             "Prediction metrics use answers 2..8 (the model needs at least one earlier answer). "
             "Mastery detection compares the final estimate with the true hidden state.\n"]
    for k, params in SCENARIOS.items():
        rng = np.random.default_rng(SEED)
        rows, finals = simulate(rng=rng, **params)
        m = metrics(rows, finals)
        lines.append(f"## {k}\nTrue learner parameters: {params}\n")
        cols = list(next(iter(m.values())).keys())
        lines.append("| Model | " + " | ".join(cols) + " |")
        lines.append("|:--|" + "|".join([":--"] * len(cols)) + "|")
        for name, v in m.items():
            lines.append(f"| {name} | " + " | ".join(f"{v[c]:.3f}" for c in cols) + " |")
        lines.append("")
    open("simulation_results.md", "w").write("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
