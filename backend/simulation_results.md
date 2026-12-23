# BKT simulation results (synthetic learners)

Settings: 500 students x 6 topics x 8 answers per topic, seed 2026. Engine parameters: P(L0)=0.2, P(T)=0.15, P(G)=0.25, P(S)=0.1.
Prediction metrics use answers 2..8 (the model needs at least one earlier answer). Mastery detection compares the final estimate with the true hidden state.

## A. Engine parameters match the learners
True learner parameters: {'true_init': 0.2, 'true_T': 0.15, 'true_G': 0.25, 'true_S': 0.1}

| Model | AUC | RMSE | LogLoss | Accuracy@0.5 | Mastery detection accuracy (>=0.70) |
|:--|:--|:--|:--|:--|:--|
| BKT | 0.757 | 0.434 | 0.556 | 0.714 | 0.886 |
| Running % (baseline) | 0.730 | 0.464 | 0.621 | 0.678 | 0.640 |

## B. Learners slip and guess more, learn slower
True learner parameters: {'true_init': 0.3, 'true_T': 0.08, 'true_G': 0.3, 'true_S': 0.2}

| Model | AUC | RMSE | LogLoss | Accuracy@0.5 | Mastery detection accuracy (>=0.70) |
|:--|:--|:--|:--|:--|:--|
| BKT | 0.672 | 0.481 | 0.661 | 0.628 | 0.825 |
| Running % (baseline) | 0.664 | 0.484 | 0.663 | 0.628 | 0.681 |

## C. Learners know more at the start, learn faster
True learner parameters: {'true_init': 0.4, 'true_T': 0.25, 'true_G': 0.2, 'true_S': 0.05}

| Model | AUC | RMSE | LogLoss | Accuracy@0.5 | Mastery detection accuracy (>=0.70) |
|:--|:--|:--|:--|:--|:--|
| BKT | 0.820 | 0.362 | 0.418 | 0.826 | 0.952 |
| Running % (baseline) | 0.801 | 0.414 | 0.521 | 0.783 | 0.753 |
