# Smart Capabilities TCC — resumo da implementação prática

**Documento técnico para integração com a parte teórica do TCC**  
**Projeto:** Smart Capabilities TCC, versão acadêmica V2  
**Distribuição examinada:** Smart-Capabilities-Compartilhar, pacote de preparação 1.0.0  
**Data de referência da inspeção:** 24/10/2026

## Escopo, fontes e cautela de leitura

Este documento descreve o código e os arquivos da distribuição, conferidos em conjunto com o projeto de desenvolvimento. As fontes principais foram server.py, db.py, allocation.py, data_generator.py, ml_model.py, process_mining.py, ollama_client.py, os arquivos HTML/CSS/JavaScript, requirements.txt, os testes, os guias de execução, README.md, INVENTARIO_ARQUIVOS.txt e RELATORIO_TESTES_DISTRIBUICAO.md.

A distribuição não é cópia byte a byte do projeto principal em todos os arquivos. Foram observadas diferenças em server.py, db.py, requirements.txt e launcher_no_exe.py. Na distribuição, CORS está limitado às origens locais configuradas, SQLite é padrão e o explorador SQL aceita somente consultas que começam com SELECT. O launcher distribuído evita iniciar outra instância quando detecta a porta 8000 em uso. Os módulos de ML, Process Mining, alocação, Copiloto, HTML e JavaScript comparados coincidem com os correspondentes do projeto principal. Este resumo prioriza o comportamento efetivo da distribuição.

O código sustenta a descrição técnica abaixo, mas não substitui a confirmação dos objetivos formais, da pergunta de pesquisa, das hipóteses ou do recorte acadêmico. Confirmar esses itens com o autor. Não foram inventadas referências bibliográficas; conceitos que precisam de fundamentação são indicados na seção de integração teórica.

## 1. Visão geral

O Smart Capabilities é uma aplicação web local voltada à gestão de projetos de software. O código reúne acompanhamento de tarefas, planejamento e alocação de capacidade, estimativas de prazo e risco, indicadores, análise de logs de processo e um Copiloto opcional. A interface apresenta o contexto de gestão de equipe/software house, mas o problema de pesquisa e o público formal do TCC não podem ser deduzidos apenas das telas.

Fluxo típico implementado:

1. Consultar Kanban, dashboard e dados disponíveis na base local.
2. Informar tipo de serviço, prazo, complexidade, prioridade e dependência externa no planejamento.
3. A API estimar prazo/risco e montar tarefas e agenda segundo templates e carga da equipe.
4. Revisar e, se desejado, gravar projeto, previsão, tarefas, alocações e eventos.
5. Consultar análises ML e Process Mining e usar o Copiloto.
6. O Copiloto resolve intenções factuais suportadas com SQL predefinido; perguntas interpretativas podem ir ao Ollama local. Sem geração, há fallback analítico local identificado.

Os módulos se complementam, mas têm papéis distintos: Kanban organiza tarefas; planejamento propõe agenda/alocação; ML estima risco e duração; Process Mining resume eventos; Copiloto comunica ou direciona a resultados sem ser a fonte das previsões.

## 2. Arquitetura e tecnologias

### 2.1 Componentes

- **Frontend:** HTML, CSS próprio e JavaScript no navegador. frontend/index.html define a aplicação; frontend/js/app.js implementa navegação e chamadas; frontend/css/style.css define apresentação. É uma interface de página única com áreas/abas.
- **Backend:** Python, FastAPI e modelos Pydantic. server.py define rotas JSON e serve a interface e os gráficos.
- **Persistência:** SQLAlchemy. O banco distribuído é SQLite em smart_capabilities.db ao lado da aplicação; db.py contém esquema e acesso.
- **Análise:** pandas e NumPy para tabelas/agregações; scikit-learn e XGBoost para pipelines de classificação/regressão; joblib para bundle serializado; Matplotlib para figuras.
- **Copiloto:** requests chama API local do Ollama, quando disponível.
- **Visualização:** Chart.js, Lucide e fontes Google são carregados por CDN. CSS e aplicação são locais, mas a experiência não é garantidamente offline.

### 2.2 Diagrama

~~~mermaid
flowchart LR
    U[Usuário no navegador] -->|HTTP local 127.0.0.1:8000| FE[HTML, CSS e JavaScript]
    FE -->|fetch JSON| API[FastAPI: server.py]
    API --> DBL[db.py / SQLAlchemy]
    DBL --> SQLITE[(SQLite local)]
    API --> PLAN[allocation.py]
    PLAN --> MODEL[ml_model.py / best_model.joblib]
    API --> PM[process_mining.py]
    PM --> LOGS[CSV local e amostra BPI]
    API --> CHAT[Copiloto factual e interpretativo]
    CHAT -->|quando disponível| OLLAMA[Ollama em 127.0.0.1:11434]
    FE -.-> CDN[Chart.js, Lucide e Google Fonts]
~~~

O launcher configura o Uvicorn em 127.0.0.1:8000. O FastAPI monta a página no caminho raiz e as figuras em /graficos_tcc.

### 2.3 Dependências da distribuição

requirements.txt declara limites inferiores, não versões exatas:

| Pacote | Uso encontrado |
|---|---|
| fastapi, uvicorn, pydantic | API ASGI, servidor e modelos/validação de requisições. |
| pandas, numpy | Tabelas e cálculos. |
| scikit-learn | Pré-processamento, pipelines, baseline, Random Forest, MLP, divisão e métricas. |
| xgboost | Classificador/regressor condicionalmente usados se a importação funcionar. |
| matplotlib | Gráficos do treinamento/avaliação ML. |
| joblib | Carregamento e gravação do bundle. |
| SQLAlchemy | Engine SQLite e execução SQL. |
| requests | HTTP do cliente Ollama. |

O XGBoost é efetivamente importado e utilizado quando disponível, mas a comparação o omite se a importação falhar; o regressor tem alternativa Random Forest. A distribuição não declara driver PostgreSQL, python-docx, PyInstaller ou ferramentas de desenvolvimento como dependências de runtime. A presença de uma biblioteca na lista, sozinha, não comprova execução de funcionalidade.

## 3. Organização dos arquivos

| Arquivo/pasta | Papel |
|---|---|
| server.py | Rotas FastAPI, modelos de requisição, composição das respostas e arquivos estáticos. |
| db.py | Localização do banco, engine, esquema e funções SQL. |
| allocation.py | Templates de serviço, seleção de recurso e cronograma. |
| data_generator.py | Dados sintéticos, equipe, histórico e log de eventos. |
| ml_model.py | Pré-processamento, avaliação, treinamento, gráficos e inferência. |
| best_model.joblib | Bundle serializado de pipelines e métricas. |
| process_mining.py | Métricas de log, retrabalho, gargalo e transições DFG. |
| ollama_client.py | URL/modelo/timeout, health check, chamada ao Ollama e erros. |
| frontend/index.html | Estrutura de telas e formulários. |
| frontend/js/app.js | Navegação, fetch, validações e renderização. |
| frontend/css/style.css | Estilo e layout. |
| dados_externos/ | CSV Desharnais e arquivo BPI preparado para a aplicação. |
| event_log_software_house.csv | Log local da fonte Software House. |
| graficos_tcc/ | Figuras de benchmark, curvas, matriz, importância, Monte Carlo e diagrama. |
| smart_capabilities.db | SQLite demonstrativo. |
| launcher_no_exe.py / INICIAR_SISTEMA.bat | Inicialização da aplicação distribuída. |
| testes, guias e metadados | Testes, instruções, relatório, inventário, manifesto e versão. |

O inventário não inclui scripts/ nem legado/; não são dependências do modo atual descrito.
## 4. Banco de dados

### 4.1 Entidades e relações

O esquema em db.py define sete entidades principais:

- **clientes:** cadastro opcional.
- **colaboradores:** cargo, senioridade, experiência, capacidade semanal, especialidades e estado ativo.
- **projetos:** cliente opcional, tipo de serviço, complexidade, prioridade, dependência externa, datas, status e atraso.
- **tarefas:** projeto, atividade, cargo, estimativa/horas, responsável, status, datas, ordem, checklist, progresso e etiquetas.
- **eventos:** caso, atividade, início/fim, recurso e papel; pode associar-se a projeto/tarefa.
- **previsoes_ml:** modelo, probabilidade, prazo, risco e instante de criação, ligada a projeto.
- **alocacoes:** projeto/tarefa, colaborador e horas alocadas.

~~~mermaid
erDiagram
    CLIENTES ||--o{ PROJETOS : atende
    PROJETOS ||--o{ TAREFAS : organiza
    COLABORADORES ||--o{ TAREFAS : responsavel
    PROJETOS ||--o{ PREVISOES_ML : recebe
    PROJETOS ||--o{ ALOCACOES : possui
    TAREFAS ||--o{ ALOCACOES : distribui
    COLABORADORES ||--o{ ALOCACOES : recebe
    PROJETOS ||--o{ EVENTOS : registra
    TAREFAS ||--o{ EVENTOS : registra
~~~

O diagrama representa chaves estrangeiras do esquema, não garante que toda instância contenha relações preenchidas. A base demonstrativa contém oito colaboradores e não tem clientes, projetos, tarefas, eventos, previsões ou alocações, conforme consulta somente leitura. O banco de desenvolvimento é separado e não integra a distribuição.

### 4.2 Persistência e dados

Na distribuição, DATABASE_URL inicia vazio e SQLite é padrão. Se configurada uma DATABASE_URL PostgreSQL, o código tenta conexão e cai para SQLite se falhar; PostgreSQL não é o caminho normal do pacote e seu driver não consta nas dependências distribuídas.

Operações específicas usam transações SQLAlchemy para projeto, previsão, tarefa, colaborador, evento e alocação. Dashboard, status, equipe, Kanban, Process Mining e resumo são principalmente leituras. POST /api/database/add-column altera o esquema e é operação de escrita.

O explorador SQL distribuído só permite instruções iniciadas por SELECT e limita resultados. É uma restrição daquela interface, não uma auditoria de segurança completa. Não testar operações de escrita na base de demonstração sem cópia descartável.

A base demonstrativa permite uma apresentação inicial reproduzível, mas é gravável. Guarde uma cópia limpa da pasta/banco antes da apresentação e restaure-a se precisar retornar ao estado inicial. Não substitua essa base pela base privada de desenvolvimento.

## 5. Funcionalidades e evidências por módulo

### 5.1 Dashboard

**Objetivo/entradas:** resumir contagens de projetos, tarefas, eventos, equipe, capacidade e resultados analíticos conforme os dados disponíveis.

**Processamento/saída:** app.js consulta status, resumo do banco, equipe e Process Mining e renderiza cartões, tabelas e gráficos. A base demonstrativa inicia sem projetos/tarefas/eventos, então indicadores correspondentes podem estar vazios ou zerados.

**Arquivos/rotas:** frontend, GET /api/status, GET /api/database/summary, GET /api/team e GET /api/process-mining. Chart.js vem de CDN.

**Evidência/limite:** há testes de handlers e sintaxe; o relatório mais recente não registra HTTP real nem revisão visual aprovada. Interpretar cada métrica conforme a fonte e o dataset.

### 5.2 Projetos e planejamento

**Objetivo/entradas:** gerar uma proposta de agenda a partir de tipo de serviço, prazo, complexidade, prioridade, dependência externa e equipe/carga.

**Processamento:** POST /api/plan chama planejar_projeto em allocation.py. O módulo decompõe o template do serviço, obtém estimativa do bundle ML e aloca por compatibilidade de cargo, senioridade/especialidade e carga. A agenda respeita horário de 09:00 a 18:00, pula fins de semana e segue a sequência/dependências do template e os limites de capacidade. Complexidade inferida por heurística quando omitida é regra de entrada, não previsão ML.

**Saída/gravação:** a interface mostra risco, prazo, tarefas e cronograma; exporta cronograma em CSV. POST /api/projects grava projeto, previsão, tarefas, alocações e eventos. O CSV demonstra exportação de arquivo, não integração por API com Jira/Azure DevOps.

**Evidência/limite:** testes cobrem planejamento e regras de calendário/capacidade. Persistência via HTTP real não está validada no relatório da distribuição.

### 5.3 Tarefas e Kanban

GET /api/kanban lê tarefas, projetos, responsáveis e sinais de risco. POST /api/kanban/create cria tarefa; POST /api/kanban/move muda status e registra eventos/transições; POST /api/kanban/smart-fill propõe campos a partir da descrição; GET e PUT /api/kanban/task/{task_id} consultam e editam detalhes. O frontend exibe cartões/filtros, modal e ações.

Tabelas relacionadas: tarefas, projetos, colaboradores, previsoes_ml e eventos. Testes verificam persistência em SQLite temporário e normalização de responsáveis. Revisão visual e escritas via HTTP continuam pendentes.

### 5.4 Equipe e colaboradores

GET /api/team apresenta equipe/capacidade. POST /api/collaborators cria, PUT /api/collaborators/{colab_id} atualiza e DELETE /api/collaborators/{colab_id} inativa por padrão; opção hard é exclusão permanente. A tabela colaboradores associa-se a tarefa/alocação. data_generator.py pode fornecer equipe de demonstração se a consulta não estiver disponível.

Testes de colaboradores usam banco temporário; não há comprovação de CRUD HTTP ou revisão visual dos modais. Horas de ocupação apresentadas não devem ser chamadas de horas reais se não estiverem persistidas.

### 5.5 Machine Learning

**Problemas previstos:** classificação binária de atraso e regressão de duração do projeto em dias.

**Atributos:** tipo de serviço, complexidade, experiência e tamanho da equipe, prioridade, dependência externa, ocupação e horas estimadas.

**Preparação/treino:** ml_model.py consolida tarefas em uma linha por projeto; OneHotEncoder trata tipo de serviço, StandardScaler trata números e ColumnTransformer/Pipeline compõem pré-processamento e estimador. Avaliação usa divisão de 25% para teste, estratificação do alvo binário e seed 42. Compara baseline majoritário, Random Forest, MLP e XGBoost se importável. Seleciona entre modelos não baseline ordenando F1 e acurácia. Regressão usa XGBoost quando disponível, com Random Forest alternativo.

avaliar_modelo treina candidatos, calcula métricas de teste e gera figuras; depois reajusta pipelines finais em todo o histórico e grava bundle via joblib. Se best_model.joblib não existir, server.py pode treinar com gerar_historico(400). data_generator.py define SEED 42 e produz dados sintéticos. Artefato serializado prova que existe um bundle carregável, não registra por si só proveniência auditável.

**Métricas efetivamente lidas do bundle distribuído:** classificador XGBoost; acurácia 0,67, F1 0,6526; baseline acurácia 0,51, F1 0,6755. Regressão: baseline MAE 6,008 dias e RMSE 7,718; modelo MAE 1,654 dias e RMSE 2,336. A F1 do baseline está acima da F1 XGBoost nesse bundle; não declarar superioridade em todas as métricas. São valores armazenados no bundle e associados à avaliação do código, não prova de generalização em dados reais.

GET /api/ml/benchmark retorna métricas e figuras; POST /api/ml/simulate retorna prazo, probabilidade e classe de risco. Planejamento também consome previsão. A galeria inclui comparação, matriz de confusão, importância, curvas MLP e simulação Monte Carlo. Gráficos são artefatos da aplicação, não substitutos do protocolo experimental.

**Limites:** o histórico gerado é sintético; não foi documentada avaliação externa em dados reais. Os testes não são avaliação científica independente. Sempre contextualizar métricas, baseline, divisão e origem dos dados.
### 5.6 Process Mining

O módulo organiza eventos por caso e tempo para calcular métricas descritivas e transições diretamente subsequentes. Não foi localizado algoritmo formal de descoberta como Inductive Miner/Alpha Miner; o DFG é formado pelas atividades consecutivas observadas.

**Entradas:** formato moderno case_id/activity/timestamp_start/timestamp_end e formato legado tarefa_id/estágio/timestamp. A fonte Software House usa event_log_software_house.csv, identificada pela API como log sintético. A fonte BPI usa dados_externos/bpi2019_eventos.csv e lê apenas as primeiras 25.000 linhas. O CSV inteiro contém 1.595.923 linhas de dados. Desharnais tem 81 linhas; validar_dados_externos.py confere a contagem, mas explicitamente não o usa para treinar ou avaliar ML.

**Cálculos:** média entre início/fim por caso (throughput/lead time); duração média por atividade para identificar gargalo; percentual de casos que contêm atividade com nome de retrabalho/correção ou atividade repetida; transições atividade→atividade, frequência e espera média; geração de Mermaid com destaque de gargalo/retrabalho.

**Evidência BPI:** validação local de 24/10/2026 processou 25.000 linhas, 9.558 casos, throughput médio 102,6 h (4,3 dias) e gargalo “Vendor creates debit memo”. São métricas do recorte lido, não do arquivo BPI inteiro. Não confundir linhas/eventos totais com eventos amostrados e casos distintos.

**Limites:** regra de retrabalho é heurística de nome/repetição; resultados dependem da semântica e qualidade dos timestamps. A rota não lê todos os eventos. Métricas descrevem o log, não demonstram causalidade ou melhoria por intervenção.

### 5.7 Copiloto, IA local e Ollama

app.js envia question e contexto opcional para POST /api/chat.

**Caminho factual:** server.py normaliza a pergunta e reconhece intenções simples: nomes/quantidade de colaboradores, número de projetos, equipe/capacidade, alocações de projeto e tarefas atrasadas. Executa SELECTs definidos no backend e retorna provider “Consulta direta ao banco”. Portanto não depende da memória do LLM. O reconhecimento por termos não é parser geral nem consulta livre a qualquer tabela.

**Caminho interpretativo:** pergunta não resolvida por regra factual segue para health check do Ollama e, se disponível, para ollama_client.py. O contexto de plano atual só é anexado em condições específicas da pergunta e se current_plan estiver presente. O prompt de sistema solicita português brasileiro, concisão, fatos do contexto e resposta final sem expor raciocínio interno. O LLM não é fonte nem deve alterar previsões ML.

| Variável | Padrão | Função |
|---|---|---|
| OLLAMA_BASE_URL | http://127.0.0.1:11434 | Endereço do Ollama. |
| OLLAMA_MODEL | qwen2.5:1.5b | Modelo configurável sem editar código. |
| OLLAMA_TIMEOUT | 30 segundos | Timeout de geração; piso de 1 segundo e fallback interno para valor inválido. |

Health check usa 3 s; listagem de modelos 5 s. Chat usa temperatura 0,2, stream falso e limite num_predict 256 tokens. Modelo não é baixado automaticamente.

**Fallback:** serviço indisponível, timeout, modelo ausente ou resposta inválida resulta em resposta analítica local identificada. Ela pode orientar o usuário aos dados calculados, mas não é resposta generativa de um LLM.

**Evidência/limite:** testes mockados cobrem resposta, timeout/modelo ausente e fallback. O último relatório não alcançou serviço real em 127.0.0.1:11434; não há validação de conversa real nesta rodada.

### 5.8 Consultas e dados externos

GET /api/database/summary fornece contagens/amostras às tabelas do explorador. POST /api/database/query aceita SELECT e limita max_linhas a 1.000. POST /api/database/add-column altera o esquema. Desharnais é conferido por contagem; BPI alimenta Process Mining amostrado; log Software House é CSV local; histórico ML vem do gerador sintético. Não há evidência de que Desharnais treine o modelo atual.
## 6. Segurança, privacidade e dependências externas

- Launcher e Uvicorn configuram 127.0.0.1:8000. Não alterar para 0.0.0.0 na apresentação.
- CORS da distribuição permite localhost e 127.0.0.1 na porta 8000, sem credenciais cross-origin e com métodos GET/POST/PUT/DELETE. CORS não é autenticação.
- Não foi localizada autenticação de usuário nas rotas/telas examinadas. Não publicar na rede sem implementar e avaliar autenticação/autorização.
- Pydantic valida tipo e limites de alguns campos. Persistência usa SQLAlchemy e parâmetros nas funções específicas; perguntas factuais do Copiloto não geram SQL a partir do texto.
- Explorador restringe instruções começando por SELECT, mas isso não é auditoria de segurança completa. add-column altera esquema.
- Base demonstrativa separada reduz exposição dos dados de desenvolvimento, mas é gravável.
- Ollama recebe localmente a pergunta e o contexto preparado. O padrão é loopback; esta revisão não testou serviço real.
- HTML carrega CDNs externas para Chart.js, Lucide e Google Fonts. Sem Internet, gráficos/ícones/fontes podem faltar. Não descrever como totalmente offline.
- requirements.txt contém limites mínimos, não lockfile. Primeira instalação requer rede para resolver dependências.

Estas constatações descrevem controles encontrados, não certificam segurança ou privacidade.

## 7. Execução no notebook e apresentação

### 7.1 Distribuição compartilhável

O guia recomenda Windows x64, Python 3.13 x64, com Python 3.10+ previsto, permissão de gravação na pasta, porta 8000 livre e Internet na primeira configuração. A compatibilidade da instalação limpa ainda precisa ser confirmada no notebook.

~~~powershell
Set-Location "CAMINHO\DA\PASTA\Smart-Capabilities-Compartilhar"
.\INICIAR_SISTEMA.bat
~~~

O BAT cria .venv local, verifica/importa dependências e instala requirements.txt nesse ambiente se faltarem; depois executa launcher_no_exe.py. Acesse http://127.0.0.1:8000; encerre com Ctrl+C. Não inicie outra instância sem identificar a primeira.

Procedimento manual isolado, ainda a validar em instalação limpa:

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
.\.venv\Scripts\python.exe .\launcher_no_exe.py
~~~

Se py -3.13 não estiver disponível, use Python compatível instalado; evite instalar dependências globalmente. A validação reportada usou bibliotecas já existentes no perfil local e não comprova instalação limpa em outro computador.

### 7.2 Projeto de desenvolvimento

INICIAR_SEM_EXE.bat do projeto prioriza runtime, depois .venv, py e Python PATH; se faltarem dependências, tenta instalá-las no interpretador escolhido. Seleção de Python global pode modificar o ambiente global. Para isolamento, crie .venv explicitamente:

~~~powershell
Set-Location "CAMINHO\DO\PROJETO"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
.\.venv\Scripts\python.exe .\launcher_no_exe.py
~~~

INICIAR_SISTEMA.bat do projeto prioriza runtime e pode selecionar executável de dist quando Python não é localizado. O executável da raiz foi identificado anteriormente como antigo. Distribuição compartilhável exclui runtime, EXE, build, dist e ZIP; para apresentação, não misture arquivos dos dois diretórios.

### 7.3 Ollama opcional

~~~powershell
ollama --version
ollama list
$env:OLLAMA_MODEL = "qwen2.5:1.5b"
$env:OLLAMA_TIMEOUT = "30"
$env:OLLAMA_BASE_URL = "http://127.0.0.1:11434"
.\INICIAR_SISTEMA.bat
~~~

O modelo precisa estar instalado no Ollama antes da apresentação; nenhum download é automático. Verifique status na aplicação, faça pergunta interpretativa e consulte nomes/contagens para confirmar o uso do banco. A integração real não foi validada na última rodada.

### 7.4 Confirmação e problemas comuns

Início bem-sucedido requer processo Uvicorn e página local acessível. Só revisão no navegador comprova interação/renderização; sintaxe e handlers não bastam. Se 8000 estiver em uso, identifique a instância antes de agir; não encerre processo desconhecido. Em falha de instalação, registre a mensagem completa e não contorne controles de rede. Falhas de gráficos/ícones/fontes podem decorrer das CDNs. Faça cópia da base demonstrativa antes de teste de escrita.

## 8. Testes e estado registrado

A fonte de resultados é RELATORIO_TESTES_DISTRIBUICAO.md. Resultado mais recente: **VALIDADO COM PENDÊNCIAS**.

| Verificação | Resultado relatado | Escopo |
|---|---|---|
| python -m unittest discover -p "test_*.py" -v | 17 testes passaram em 9,980 s, 24/10/2026, em cópia temporária. | Testes com SQLite temporário e handlers chamados diretamente; inclui Ollama mockado, não HTTP real. |
| node --check .\\frontend\\js\\app.js | Passou. | Sintaxe JavaScript, não renderização. |
| Compilação sintática Python | 11 módulos passaram. | Sintaxe, não inicialização. |
| Instalação de requirements.txt | Não concluída por getaddrinfo failed/acesso negado. | Instalação limpa continua pendente. |
| HTTP | Nenhuma rota recebeu status confirmado na rodada mais recente; socket local bloqueado antes da resposta. | Nenhum endpoint aprovado por HTTP. |
| Ollama real | Não alcançado em 127.0.0.1:11434. | Mocks não comprovam integração real. |
| Revisão visual | Não executada. | Sem aprovação de layout/interação/CDN. |
| Manifesto | 35 entradas foram verificadas antes deste novo documento. | Após inclusão, recalcular e verificar manifesto. |

A suíte cobre regras de calendário/serviços, seleção de métricas, planejamento, persistência em DB isolado, fallback do Copiloto, consultas factuais com banco temporário, rejeição de operações de escrita no explorador, normalização de responsáveis e chamadas Ollama mockadas. Teste direto de handler não é despacho HTTP.

A validação de dados de 24/10/2026 conferiu 81 linhas Desharnais e 1.595.923 linhas BPI; processou 25.000 eventos (9.558 casos), throughput 102,6 h/4,3 dias e gargalo “Vendor creates debit memo”. Isso é validação do CSV/recorte local, não HTTP nem validação ML no Desharnais.
## 9. Pendências e próximos passos

### Prioridade para a apresentação

1. Validar instalação limpa no notebook com Python compatível, sem reutilizar .venv e com acesso autorizado ao índice. Guardar o log.
2. Testar por HTTP a página/status, equipe, Kanban, resumo, benchmark/simulação ML, Process Mining e Copiloto. Registrar método, URL, status e resultado. Escritas somente em banco descartável.
3. Revisar visualmente abas, gráficos, formulário válido/inválido, planejamento, Kanban, modais, Escape/clique no fundo, teclado/foco, tela estreita e console/CDN.
4. Se Ollama for apresentado, testar serviço/modelo real, pergunta interpretativa e factual e fallback sem Ollama.
5. Confirmar a cópia limpa demonstrativa e manter banco de desenvolvimento fora do pacote.

### Confirmações acadêmicas

- Confirmar problema de pesquisa, objetivos, hipóteses, público e contribuição efetivamente avaliada.
- Conferir se referências citadas em comentários/README/relatório existem na bibliografia final e sustentam as afirmações.
- Confirmar origem, licença e transformação dos CSV externos, especialmente BPI, e incluir referência verificada.
- Para alegações de generalização, executar validação independente representativa e comparar com baseline. Dados sintéticos não demonstram desempenho real.
- Explicar recorte BPI e heurísticas de retrabalho/gargalo na metodologia.

### Melhorias futuras, sem tratá-las como requisitos atuais

Autenticação multiusuário, observabilidade, teste HTTP automatizado em ambiente com loopback, alternativa local para CDNs, lockfile e validação longitudinal podem ser avaliados como evolução. Não são descritos como implementados.

## 10. Como relacionar a implementação prática ao referencial teórico

A coluna “afirmação sustentada” limita-se à evidência técnica. A fundamentação acadêmica precisa ser pesquisada e conferida separadamente.

| Tema | Evidência prática | Afirmação que pode ser sustentada | Pesquisa/confirmação necessária |
|---|---|---|---|
| Sistema web/cliente-servidor | frontend/index.html, app.js, server.py e launcher | Navegador local consome backend Python por HTTP e recebe JSON. | Conceitos de arquitetura web e adequação ao escopo. |
| API REST | Rotas FastAPI e modelos Pydantic em server.py | Operações estão expostas como endpoints HTTP com verbos/payloads definidos. | Critérios REST; não classificar automaticamente como RESTful sem avaliar princípios. |
| Banco relacional | db.py, tabelas e FKs | Projetos/tarefas/equipe/eventos/previsões/alocações são persistidos em tabelas relacionais. | Normalização, integridade e transações. “3FN” exige análise formal, não apenas diagrama. |
| BI e visualização | Dashboard, Chart.js e endpoints summary/status | Contagens e métricas são apresentadas em cartões, tabelas e gráficos. | Conceitos de BI/KPI e avaliação de utilidade; visualização não prova qualidade decisória. |
| Planejamento de recursos | allocation.py, POST /api/plan | Previsão e heurísticas/restrições produzem uma proposta de agenda e alocação. | Escalonamento, alocação e limites de heurísticas frente a otimização. |
| ML supervisionado | ml_model.py, data_generator.py, bundle e simulação | Pipeline treina classificação binária e regressão tabular, com divisão treino/teste e métricas. | Aprendizado supervisionado, validade, leakage, baseline, calibração e generalização. |
| XGBoost | Modelos condicionais e benchmark | XGBoost participa da comparação e aparece como classificador no bundle. | Fundamentos e justificativa experimental; F1 registrado é inferior ao baseline. |
| Process Mining | process_mining.py, logs e endpoint | Log é agrupado por caso/atividade/tempo para throughput, retrabalho, gargalo e DFG. | Event log, DFG e técnicas de descoberta/conformidade; código não mostra miner formal de descoberta. |
| LLM/IA local | ollama_client.py e /api/chat | Regras SQL factuais são separadas de geração local opcional e fallback analítico. | LLM, grounding/RAG se pertinente — não chamar de RAG sem recuperação semântica. Avaliar alucinação. |
| Testes e validade | test_allocation.py, test_functional_api.py e relatório | Existem testes com DB isolado, mocks e verificações estáticas; HTTP/visual/LLM real são distintos e pendentes. | Níveis de teste e validade interna/externa. |

Pesquisar fontes acadêmicas em bases confiáveis e conferir bibliografia institucional. Este documento não atribui autores, anos ou DOI nem valida as citações que aparecem em comentários de código.

## 11. Síntese

A distribuição implementa frontend web, API local, SQLite, planejamento, pipelines ML, análise descritiva de logs e Copiloto opcional. As evidências mais fortes recentes são a suíte de 17 testes em SQLite temporário, verificações de sintaxe e reprodução local da contagem/amostra BPI.

Instalação limpa, HTTP real, Ollama real e revisão visual permanecem pendentes por limitações registradas em RELATORIO_TESTES_DISTRIBUICAO.md. Este documento é um mapa técnico para integrar prática e teoria, sem substituir a confirmação de objetivos formais, fontes bibliográficas ou validade experimental.
