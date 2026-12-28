# Datasets Externos do TCC

Esta pasta contém arquivos usados para inspeções e demonstrações externas. A presença dos CSVs não significa que uma avaliação de generalização de ML tenha sido executada.

---

## 1. Dataset Desharnais (Estimativa de Esforço de Software)
* **Origem:** 81 projetos de software reais de uma software house canadense (Shepperd & Schofield, 1997).
* **Onde baixar:**
  * OpenML: [https://www.openml.org/search?type=data&id=1074](https://www.openml.org/search?type=data&id=1074) (dataset "desharnais")
  * Salve o arquivo nesta pasta como: `dados_externos/desharnais.csv`
* **Estado:** o arquivo contém 81 linhas de projeto. O repositório não implementa uma avaliação de ML reproduzível nesse conjunto; não se deve afirmar generalização do modelo a partir apenas da contagem do CSV.

---

## 2. BPI Challenge (Logs Reais de Process Mining)
* **Origem:** TU Eindhoven / 4TU.ResearchData
* **Onde baixar:** [https://data.4tu.nl/](https://data.4tu.nl/) (buscar por "BPI Challenge")
* **Arquivo incluído:** `bpi2019_eventos.csv` contém 1.595.923 linhas de dados. A rota da aplicação e o script `validar_dados_externos.py` processam a amostra inicial de 25.000 eventos.
* **Reprodução:** na raiz do repositório, execute `.venv\Scripts\python.exe validar_dados_externos.py`. O script verifica as contagens e confirma o throughput e gargalo calculados pelo `process_mining.py` para essa amostra. Isso não equivale a validar a generalização do classificador de ML.
