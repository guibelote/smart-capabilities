"""
ml_model.py
Pipeline analítico do TCC: classificação de atraso + regressão de prazo.

Os transformadores são ajustados exclusivamente no conjunto de treino durante
a avaliação. Após o benchmark, um pipeline final é ajustado em todo o histórico
somente para produção, evitando leakage na etapa de avaliação.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import warnings
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import (accuracy_score, f1_score, confusion_matrix, ConfusionMatrixDisplay,
                             mean_absolute_error, mean_squared_error)
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

try:
    from xgboost import XGBClassifier, XGBRegressor
    HAS_XGB = True
except Exception:
    HAS_XGB = False

import sys

def _find_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    cwd = Path.cwd().resolve()
    if (cwd / "smart_capabilities.db").exists():
        return cwd
    cur = Path(__file__).resolve().parent
    for p in [cur, cur.parent, cur.parent.parent]:
        if (p / "smart_capabilities.db").exists():
            return p
    return cur

SEED = 42
BASE_DIR = _find_base_dir()
MODEL_PATH = BASE_DIR / "best_model.joblib"
PLOT_DIR = BASE_DIR / "graficos_tcc"

CATEGORICAL = ["tipo_servico"]
NUMERIC = ["complexidade", "experiencia_equipe", "tamanho_equipe",
           "prioridade", "tem_dependencia_externa", "ocupacao_equipe", "horas_estimadas"]
FEATURES = CATEGORICAL + NUMERIC

@dataclass
class ResultadoAvaliacao:
    modelo_melhor: str
    acuracia: float
    f1_score: float
    mae_ia: float
    rmse_ia: float
    modelos: pd.DataFrame
    matriz_confusao: np.ndarray

@dataclass
class ModelBundle:
    classifier: Pipeline
    regressor: Pipeline
    feature_names: list[str]
    best_classifier_name: str
    classification_metrics: dict
    regression_metrics: dict

def _project_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Consolida subtarefas em uma observação por projeto."""
    required = set(FEATURES + ["project_id", "atrasado", "duracao_projeto_dias"])
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Colunas ausentes no histórico: {sorted(missing)}")
    agg = df.groupby("project_id", as_index=False).agg({
        "tipo_servico": "first",
        "complexidade": "first",
        "experiencia_equipe": "first",
        "tamanho_equipe": "first",
        "prioridade": "first",
        "tem_dependencia_externa": "first",
        "ocupacao_equipe": "mean",
        "horas_estimadas": "sum",
        "atrasado": "first",
        "duracao_projeto_dias": "first",
    })
    return agg

def _preprocessor() -> ColumnTransformer:
    return ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
        ("num", StandardScaler(), NUMERIC),
    ], remainder="drop")

def _classification_models() -> dict:
    models = {
        "Baseline (Majoritário)": DummyClassifier(strategy="most_frequent"),
        "Random Forest": RandomForestClassifier(n_estimators=350, max_depth=8, min_samples_leaf=2,
                                                 class_weight="balanced", random_state=SEED, n_jobs=-1),
        "MLP": MLPClassifier(hidden_layer_sizes=(64, 32), activation="relu", alpha=.001,
                             learning_rate_init=.003, max_iter=300, early_stopping=True,
                             validation_fraction=.20, random_state=SEED),
    }
    if HAS_XGB:
        models["XGBoost"] = XGBClassifier(
            n_estimators=300, max_depth=4, learning_rate=.04, subsample=.85,
            colsample_bytree=.85, objective="binary:logistic", eval_metric="logloss",
            random_state=SEED, n_jobs=-1
        )
    return models

def _regression_model():
    if HAS_XGB:
        return XGBRegressor(n_estimators=300, max_depth=4, learning_rate=.04,
                            subsample=.85, colsample_bytree=.85, objective="reg:squarederror",
                            random_state=SEED, n_jobs=-1)
    return RandomForestRegressor(n_estimators=350, max_depth=8, min_samples_leaf=2,
                                 random_state=SEED, n_jobs=-1)

def _pipeline(model):
    return Pipeline([("preprocess", _preprocessor()), ("model", model)])

def _classification_summary(metrics: pd.DataFrame, model_name: str) -> dict[str, float]:
    """Retorna métricas da linha do classificador nomeado, sem depender da ordenação."""
    selected = metrics.loc[metrics["modelo"].eq(model_name)]
    if len(selected) != 1:
        raise ValueError(f"Resultado único não encontrado para o modelo '{model_name}'.")
    row = selected.iloc[0]
    return {"accuracy": float(row["accuracy"]), "f1": float(row["f1"])}

def _ensure_plot_dir():
    PLOT_DIR.mkdir(parents=True, exist_ok=True)

def _plot_model_comparison(metrics: pd.DataFrame):
    _ensure_plot_dir()
    x = np.arange(len(metrics))
    w = .36
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.bar(x-w/2, metrics["accuracy"], width=w, label="Acurácia")
    ax.bar(x+w/2, metrics["f1"], width=w, label="F1-score")
    baseline = float(metrics.loc[metrics["modelo"].str.startswith("Baseline"), "accuracy"].iloc[0])
    ax.axhline(baseline, linestyle="--", label=f"Baseline = {baseline:.2f}")
    ax.set_xticks(x, metrics["modelo"], rotation=20, ha="right")
    ax.set_ylim(0, 1.05); ax.set_ylabel("Score"); ax.set_title("Comparação de modelos — classificação")
    ax.legend(); fig.tight_layout()
    fig.savefig(PLOT_DIR/"01_comparacao_modelos.png", dpi=220); plt.close(fig)

def _plot_confusion(y_true, pred, model_name):
    _ensure_plot_dir()
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ConfusionMatrixDisplay(confusion_matrix(y_true, pred), display_labels=["No prazo", "Atrasado"]).plot(ax=ax, values_format="d", cmap="Blues")
    ax.set_title(f"Matriz de Confusão — {model_name}")
    fig.tight_layout(); fig.savefig(PLOT_DIR/"03_matriz_confusao.png", dpi=220); plt.close(fig)

def _plot_feature_importance(pipe: Pipeline):
    _ensure_plot_dir()
    model = pipe.named_steps["model"]
    if not hasattr(model, "feature_importances_"):
        return
    names = pipe.named_steps["preprocess"].get_feature_names_out()
    imp = pd.Series(model.feature_importances_, index=names).sort_values().tail(15)
    fig, ax = plt.subplots(figsize=(9, 6))
    imp.plot.barh(ax=ax)
    ax.set_title("Features mais determinantes para o atraso")
    ax.set_xlabel("Importância")
    fig.tight_layout(); fig.savefig(PLOT_DIR/"04_feature_importance.png", dpi=220); plt.close(fig)

def _plot_mlp_learning(X_train, y_train, X_val, y_val):
    """Treina uma MLP incrementalmente para produzir curvas por época."""
    _ensure_plot_dir()
    prep = _preprocessor()
    Xtr = prep.fit_transform(X_train)
    Xv = prep.transform(X_val)
    mlp = MLPClassifier(hidden_layer_sizes=(64,32), alpha=.001, learning_rate_init=.003,
                        max_iter=1, warm_start=True, random_state=SEED, shuffle=True)
    classes = np.array([0,1])
    acc, loss = [], []
    for _ in range(80):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            mlp.partial_fit(Xtr, y_train, classes=classes)
        acc.append(accuracy_score(y_val, mlp.predict(Xv)))
        loss.append(float(mlp.loss_))
    fig, ax = plt.subplots(figsize=(9,5))
    ax.plot(range(1,81), acc, label="Accuracy (validação)")
    ax.set_xlabel("Época"); ax.set_ylabel("Accuracy"); ax.set_ylim(0,1.05)
    ax2 = ax.twinx()
    ax2.plot(range(1,81), loss, linestyle="--", label="Loss")
    ax2.set_ylabel("Loss")
    ax.set_title("Curvas de aprendizado da Rede Neural")
    fig.tight_layout(); fig.savefig(PLOT_DIR/"02_curvas_aprendizado_mlp.png", dpi=220); plt.close(fig)

def _plot_monte_carlo(df: pd.DataFrame, n=5000):
    """Propaga a variância histórica das atividades para o prazo do projeto."""
    _ensure_plot_dir()
    samples = []
    grouped = df.groupby("atividade")["horas_reais"]
    for _ in range(n):
        total_h = 0.0
        for activity, vals in grouped:
            arr = vals.to_numpy()
            total_h += float(np.random.default_rng().choice(arr))
        samples.append(total_h / 8.0)
    samples = np.asarray(samples)
    fig, ax = plt.subplots(figsize=(9,5))
    ax.hist(samples, bins=45, density=True)
    p50, p80, p95 = np.percentile(samples, [50,80,95])
    for p, label in [(p50,"P50"),(p80,"P80"),(p95,"P95")]:
        ax.axvline(p, linestyle="--", label=f"{label}: {p:.1f} dias")
    ax.set_xlabel("Prazo simulado (dias úteis)"); ax.set_ylabel("Densidade")
    ax.set_title("Monte Carlo — 5.000 simulações do prazo final")
    ax.legend(); fig.tight_layout(); fig.savefig(PLOT_DIR/"05_monte_carlo.png", dpi=220); plt.close(fig)
    return {"p50": round(float(p50),1), "p80": round(float(p80),1), "p95": round(float(p95),1)}

def treinar_modelo(df_historico: pd.DataFrame) -> ModelBundle:
    """Treina o bundle final e salva best_model.joblib."""
    bundle, _ = avaliar_modelo(df_historico, salvar_modelo=True)
    return bundle

def avaliar_modelo(df_historico: pd.DataFrame, salvar_modelo: bool = True) -> tuple[ModelBundle, ResultadoAvaliacao]:
    df = _project_dataset(df_historico)
    train, test = train_test_split(df, test_size=.25, stratify=df["atrasado"], random_state=SEED)
    Xtr, Xte = train[FEATURES], test[FEATURES]
    ytr, yte = train["atrasado"], test["atrasado"]

    rows = []
    fitted = {}
    for name, estimator in _classification_models().items():
        pipe = _pipeline(estimator)
        pipe.fit(Xtr, ytr)
        pred = pipe.predict(Xte)
        rows.append({"modelo": name, "accuracy": accuracy_score(yte,pred), "f1": f1_score(yte,pred, zero_division=0)})
        fitted[name] = pipe
    metrics = pd.DataFrame(rows).sort_values(["f1","accuracy"], ascending=False).reset_index(drop=True)
    # O baseline participa da comparação, mas nunca pode ser selecionado como modelo de produção.
    non_baseline = metrics[~metrics["modelo"].str.startswith("Baseline")]
    best_name = non_baseline.iloc[0]["modelo"]
    best_pipe = fitted[best_name]
    best_pred = best_pipe.predict(Xte)

    # Curvas e gráficos para o TCC.
    _plot_model_comparison(metrics)
    _plot_confusion(yte, best_pred, best_name)
    # Feature importance: RF é exibida para interpretação mesmo quando outro
    # classificador é escolhido como melhor F1.
    if "Random Forest" in fitted:
        _plot_feature_importance(fitted["Random Forest"])
    # MLP sempre é avaliada separadamente para documentar seu comportamento.
    val_tr, val = train_test_split(train, test_size=.20, stratify=train["atrasado"], random_state=SEED)
    _plot_mlp_learning(val_tr[FEATURES], val_tr["atrasado"], val[FEATURES], val["atrasado"])

    # Regressão: baseline vs modelo.
    reg_base = _pipeline(DummyRegressor(strategy="mean"))
    reg = _pipeline(_regression_model())
    yreg_tr, yreg_te = train["duracao_projeto_dias"], test["duracao_projeto_dias"]
    reg_base.fit(Xtr, yreg_tr); reg.fit(Xtr, yreg_tr)
    pred_reg = reg.predict(Xte)
    pred_base = reg_base.predict(Xte)
    reg_metrics = {
        "baseline_mae": float(mean_absolute_error(yreg_te,pred_base)),
        "model_mae": float(mean_absolute_error(yreg_te,pred_reg)),
        "baseline_rmse": float(np.sqrt(mean_squared_error(yreg_te,pred_base))),
        "model_rmse": float(np.sqrt(mean_squared_error(yreg_te,pred_reg))),
    }

    # Ajuste final pós-avaliação: produção usa todo o histórico, mas os números
    # acima permanecem exclusivamente out-of-sample.
    final_clf = _pipeline(_classification_models()[best_name])
    final_reg = _pipeline(_regression_model())
    final_clf.fit(df[FEATURES], df["atrasado"])
    final_reg.fit(df[FEATURES], df["duracao_projeto_dias"])
    feature_names = list(final_clf.named_steps["preprocess"].get_feature_names_out())

    classification_metrics = _classification_summary(metrics, best_name)
    baseline_row = metrics.loc[metrics["modelo"].str.startswith("Baseline")].iloc[0]
    classification_metrics["baseline_accuracy"] = float(baseline_row["accuracy"])
    classification_metrics["baseline_f1"] = float(baseline_row["f1"])

    bundle = ModelBundle(final_clf, final_reg, feature_names, best_name,
                         classification_metrics, reg_metrics)
    mc = _plot_monte_carlo(df_historico)

    resultado = ResultadoAvaliacao(
        modelo_melhor=best_name,
        acuracia=round(float(metrics.loc[metrics["modelo"].eq(best_name), "accuracy"].iloc[0]),4),
        f1_score=round(float(metrics.loc[metrics["modelo"].eq(best_name), "f1"].iloc[0]),4),
        mae_ia=round(reg_metrics["model_mae"],2),
        rmse_ia=round(reg_metrics["model_rmse"],2),
        modelos=metrics.round(4),
        matriz_confusao=confusion_matrix(yte,best_pred),
    )
    if salvar_modelo:
        joblib.dump(bundle, MODEL_PATH)
    return bundle, resultado

def prever_prazos(modelo, df_novas_tarefas: pd.DataFrame,
                   experiencia_equipe_media: float = 3.0, tamanho_equipe: int = 4) -> pd.DataFrame:
    """API de inferência compatível com o protótipo antigo."""
    if isinstance(modelo, (str, Path)):
        modelo = joblib.load(modelo)
    df = df_novas_tarefas.copy()
    if "tipo_servico" not in df: df["tipo_servico"] = "Site Institucional"
    if "ocupacao_equipe" not in df: df["ocupacao_equipe"] = .75
    if "horas_estimadas" not in df:
        df["horas_estimadas"] = 8.0 + df["complexidade"].astype(float) * 4
    df["experiencia_equipe"] = float(experiencia_equipe_media)
    df["tamanho_equipe"] = int(tamanho_equipe)
    df["prazo_previsto_dias"] = np.maximum(modelo.regressor.predict(df[FEATURES]), .5).round(1)
    if hasattr(modelo.classifier, "predict_proba"):
        df["prob_atraso"] = modelo.classifier.predict_proba(df[FEATURES])[:,1].round(3)
    else:
        df["prob_atraso"] = modelo.classifier.predict(df[FEATURES]).astype(float)
    df["risco_atraso"] = np.where(df["prob_atraso"] >= .65, "Alto",
                           np.where(df["prob_atraso"] >= .35, "Medio", "Baixo"))
    return df

if __name__ == "__main__":
    from data_generator import gerar_historico
    historico = gerar_historico(400)
    bundle, resultado = avaliar_modelo(historico)
    print(resultado)
    print(f"Modelo salvo em: {MODEL_PATH}")
