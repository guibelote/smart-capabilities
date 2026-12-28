# Smart Capabilities

**Plataforma inteligente para gestão autônoma de projetos utilizando Inteligência Artificial**

Trabalho de Conclusão de Curso — Bacharelado em Engenharia de Computação  
Centro Universitário Fundação Santo André (FAENG), 2026

**Autores:** Guilherme Belote Lima da Silva, Marcos Roberto dos Santos Junior e Vinicius Santos Barboza  
**Orientadora:** Profa. Dra. Marilda Fátima Souza Da Silva

## Sobre o projeto

O Smart Capabilities é uma aplicação web de apoio à decisão na gestão de projetos de software. A motivação parte da recorrência de atrasos, retrabalho e fragmentação de informações em equipes que, mesmo usando ferramentas digitais de gestão, dependem fortemente da experiência individual do gestor.

A plataforma organiza tarefas, estima prazos e riscos de atraso e apoia a distribuição de recursos com técnicas de Inteligência Artificial, reunindo em um único lugar:

- **Quadro Kanban** e painel de indicadores do projeto
- **Planejamento e alocação inteligente de equipe**
- **Modelos supervisionados** de classificação e regressão (XGBoost e Random Forest) para prever atraso e duração de tarefas
- **Process Mining** sobre logs de eventos, identificando gargalos, taxa de retrabalho e fluxos de transição entre atividades
- **Copiloto** que combina consultas diretas ao banco de dados com um modelo de linguagem local (Ollama, opcional)

Os modelos foram treinados com histórico sintético e avaliados em dados de teste, superando uma baseline majoritária na estimativa de prazo e na classificação de risco. A validação com dados reais de projetos permanece como etapa futura.

## Tecnologias

- **Backend:** Python com FastAPI e Uvicorn
- **Banco de dados:** SQLite (SQLAlchemy)
- **Machine Learning:** scikit-learn, XGBoost, pandas, NumPy, joblib
- **Frontend:** HTML, CSS e JavaScript (Chart.js e Lucide via CDN)
- **Copiloto:** Ollama local (opcional, padrão `qwen2.5:1.5b`)

## Como executar

Requisitos: Python 3.13 x64 recomendado (3.10+ pode funcionar) e a porta local 8000 livre.

### Windows

1. Execute `INICIAR_SISTEMA.bat`. Na primeira execução, ele cria `.venv` nesta pasta e instala `requirements.txt` nesse ambiente isolado.
2. Acesse [http://127.0.0.1:8000](http://127.0.0.1:8000) se o navegador não abrir sozinho.
3. Para encerrar, pressione `Ctrl+C` na janela do servidor.

### Manual (qualquer sistema)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python launcher_no_exe.py
```

O backend escuta somente em `127.0.0.1`. Não exponha o servidor para a rede.

O banco `smart_capabilities.db` incluído é demonstrativo: mantém o esquema e oito colaboradores de exemplo, sem projetos, tarefas, eventos ou previsões. As alterações feitas pela interface ficam nesse arquivo local.

Detalhes de instalação, Ollama e solução de problemas estão em [`docs/GUIA_INSTALACAO.md`](docs/GUIA_INSTALACAO.md) e [`docs/COMO_EXECUTAR.txt`](docs/COMO_EXECUTAR.txt).

## Estrutura

| Arquivo | Descrição |
| --- | --- |
| `server.py` | Servidor FastAPI e rotas da API |
| `db.py` | Modelo de dados e acesso ao SQLite |
| `ml_model.py` | Treinamento e inferência dos modelos de ML |
| `allocation.py` | Planejamento e alocação de equipe |
| `process_mining.py` | Análise de logs de eventos |
| `ollama_client.py` | Cliente do copiloto com modelo local |
| `data_generator.py` | Geração do histórico sintético |
| `frontend/` | Interface web (HTML, CSS e JavaScript) |
| `graficos_tcc/` | Gráficos e diagrama usados na monografia |
| `docs/` | Monografia, guia de instalação e relatórios |

## Testes

```bash
python -m pytest test_allocation.py test_functional_api.py
```

Os testes usam SQLite temporário para gravações e não alteram o banco demonstrativo.

## Palavras-chave

Gestão de projetos · Inteligência Artificial · Aprendizado de máquina · Mineração de processos · Plataforma web
