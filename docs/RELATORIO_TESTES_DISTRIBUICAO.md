# Relatório da distribuição — Smart Capabilities TCC

**Pacote:** 1.0.0 (versão de preparação)  
**Preparado em:** 24/10/2026  
**Pasta:** diretório desta distribuição, `Smart-Capabilities-Compartilhar` (ao lado do projeto original)  
**Modo escolhido:** código-fonte com ambiente `.venv` local criado pelo inicializador.

## Resultado da auditoria

A distribuição foi montada separadamente do projeto original e usa código-fonte atual da raiz. Não leva o executável da raiz nem a distribuição `dist`: os dois binários são distintos e anteriores às atualizações de código-fonte de outubro de 2026; não há prova de que correspondam a esta revisão. Também não leva a cópia antiga de módulos em `runtime\app`.

O banco original foi aberto somente em modo leitura durante a inspeção. Ele contém 404 projetos, 2.291 tarefas, 2.433 eventos e registros associados; por isso não foi compartilhado. A cópia demonstrativa `smart_capabilities_demo.db` foi conferida em modo somente leitura e contém o esquema e oito colaboradores de exemplo, sem projetos, tarefas, eventos ou previsões. Essa cópia foi colocada como `smart_capabilities.db` na distribuição. As gravações feitas pelo usuário passam a afetar somente o banco dentro da pasta extraída.

A auditoria verificou que `runtime\python.exe` é Python 3.14 e que, neste computador, suas dependências vêm de `AppData\Roaming\Python\Python314\site-packages`. Com `PYTHONNOUSERSITE=1`, FastAPI não pôde ser importado. Portanto esse runtime não é autocontido e foi excluído. A pasta `.venv` do projeto também não é compartilhável: contém referência ao caminho local de instalação do Python. O BAT cria um novo ambiente `.venv` local na primeira inicialização e instala nele as dependências, sem instalação global; essa etapa exige Internet.

## Correções incluídas somente nesta cópia

- `db.py`: SQLite passa a ser o padrão sem tentativa de conexão PostgreSQL com credencial placeholder; `DATABASE_URL` permanece como override do código, mas PostgreSQL não é suportado nesta cópia porque o driver não foi distribuído. O explorador SQL aceita somente instruções iniciadas por `SELECT`.
- `server.py`: CORS permite somente as origens `127.0.0.1:8000` e `localhost:8000`, sem credenciais cross-origin. O backend continua destinado ao uso local.
- `launcher_no_exe.py`: se a porta 8000 já estiver em uso, mostra o endereço da instância e retorna sem iniciar outra.
- `INICIAR_SISTEMA.bat`: cria ambiente virtual por usuário/pasta, instala dependências somente ali e inicia o launcher do código-fonte. Não exige Ollama.
- `requirements.txt`: contém dependências identificadas como necessárias à aplicação; não inclui PyInstaller, drivers PostgreSQL, python-docx ou ferramentas de desenvolvimento não usadas pelo runtime da distribuição.
- Documentação explica instalação, CDN, banco demonstrativo, configuração do Ollama e limitações. O modelo padrão é `qwen2.5:1.5b`, selecionável por `OLLAMA_MODEL`, com timeout padrão de 30 s e limite de saída de 256 tokens. Nenhum modelo é baixado automaticamente.
- Foi acrescentado teste para provar que tentativa de `DELETE` pelo explorador é rejeitada sem alterar registros no SQLite temporário.

## Testes executados na pasta de distribuição

- `python -m unittest discover -p "test_*.py" -v`: **17 testes passaram** em 16,336 s. Incluem planejamento, ML, Process Mining com dados locais, persistência em banco temporário, Copiloto mockado/fallback, SQL somente leitura e caminhos funcionais.
- `node --check .\frontend\js\app.js`: passou.
- Compilação sintática de 11 arquivos Python: passou (`allocation.py`, `data_generator.py`, `db.py`, `launcher_no_exe.py`, `ml_model.py`, `ollama_client.py`, `process_mining.py`, `server.py`, `test_allocation.py`, `test_functional_api.py`, `validar_dados_externos.py`).
- Checagem de arquivos obrigatórios: nenhum ausente. Não foram encontrados `.bak`, `.exe`, `.zip`, `__pycache__`, `runtime`, `.venv`, `build` ou `dist` na distribuição.
- Resolução de caminho de `server.BASE_DIR`, SQLite, modelo ML, frontend, dados externos e gráficos apontou para dentro da nova pasta.
- O teste do ramo do launcher com porta simulada como ocupada imprimiu o aviso esperado e não chamou Uvicorn. CORS e SQLite padrão foram conferidos na configuração carregada.
- Os testes de escrita usam banco SQLite temporário sob a pasta de distribuição e o removem ao final; nenhum teste escreveu no banco demonstrativo ou no banco original.

**Limite dos testes:** os testes foram executados a partir da nova pasta usando o Python 3.14 disponível no computador atual; as bibliotecas vieram do site-packages do perfil local, fora da distribuição. Isso verifica o código e os dados copiados neste host, mas não prova uma instalação limpa em outro computador nem a execução do BAT com uma `.venv` recém-criada. Nenhuma dependência foi instalada nesta etapa.

## HTTP, navegador e Ollama real

Não foram declarados endpoints aprovados por HTTP. Na pré-checagem, `connect_ex(('127.0.0.1', 8000))` retornou `0` (conexão aceita), então não iniciei outro servidor. `Get-NetTCPConnection` e `netstat -ano` não retornaram o proprietário; `Get-CimInstance Win32_Process` falhou com: **“Acesso a um recurso CIM não estava disponível para o cliente.”** Para evitar interferir em uma instância preexistente, não fiz requisições HTTP à porta ocupada.

A inspeção visual também ficou pendente. Havia uma janela Edge titulada Smart Capabilities, mas a ferramenta de controle encerrou a tentativa porque não conseguiu determinar a URL atual com confiança suficiente para aplicar a política: **“could not determine the current browser URL on Windows with enough confidence to enforce policy.”** A interface não está declarada visualmente aprovada.

Não fiz uma chamada generativa a uma instalação real do Ollama nesta revisão. Os testes mockados cobriram timeout, modelo ausente, payload não streaming e resposta. O teste real pode ser feito manualmente depois de liberar a porta e iniciar a cópia distribuída.

## Conteúdo deliberadamente excluído

- Banco de desenvolvimento e bancos históricos: dados de projeto/tarefa não necessários à demonstração.
- Executáveis da raiz e `dist`, `build`, ZIP candidato v4 e extrações: são artefatos do original, não são comprovadamente atuais para esta cópia e foram preservados no local.
- `runtime`, `runtime\app` e `.venv`: runtime não autocontido, módulos duplicados/antigos e ambiente com caminho local.
- Backups, logs, caches, `__pycache__`, diretórios temporários de auditoria e validações anteriores.
- `app_launcher.py`, scripts de build e guia exclusivo para apresentação à banca: não são necessários para o modo fonte escolhido. O launcher distribuído é `launcher_no_exe.py`.
- Dependências de geração de documentos, PostgreSQL e PyInstaller não usadas pelo modo demonstrativo SQLite.
- Nenhum modelo de linguagem Ollama.

A distribuição inclui o backend e módulos Python atuais, testes, frontend, gráficos acadêmicos, modelo ML serializado existente, log sintético, datasets externos documentados (incluindo BPI, aproximadamente 97 MB), banco demonstrativo, documentação e inicializador. A interface usa CDNs e, portanto, não é totalmente offline.

## Como iniciar em outro computador

1. Instale Python 3.13 x64 (recomendado; o BAT aceita Python 3.10+ disponível no `py` ou no PATH).
2. Extraia a pasta inteira e execute `INICIAR_SISTEMA.bat`.
3. Na primeira inicialização, mantenha conexão à Internet para criação de `.venv` e instalação de `requirements.txt`.
4. Acesse `http://127.0.0.1:8000`. Pressione `Ctrl+C` na janela do servidor para encerrar.
5. Ollama é opcional. Para respostas generativas, instale Ollama e `qwen2.5:1.5b` manualmente, defina `OLLAMA_MODEL` (e, se necessário, `OLLAMA_TIMEOUT`) na sessão PowerShell e execute o BAT. Consultas factuais suportadas e fallback continuam disponíveis sem o LLM.

## Próximas validações recomendadas

1. Depois de liberar a porta 8000, testar por HTTP a cópia, sem usar a instância existente; incluir preflight CORS e consultas somente leitura.
2. Fazer inspeção visual no navegador pela pasta distribuída, cobrindo as abas, gráficos, formulários, foco/teclado e tela estreita.
3. Em um computador ou conta Windows limpa, executar a primeira instalação via BAT e confirmar a criação da `.venv` e a instalação das dependências.
4. Com Ollama já instalado, testar uma pergunta interpretativa e uma consulta factual, sem instalar modelo automaticamente.

Nenhum executável ou ZIP foi gerado. O relatório não representa validação total da aplicação.


## Preservação da origem

Comparações SHA-256 antes/depois confirmaram que estes artefatos do projeto original continuam byte a byte iguais:

| Artefato | SHA-256 confirmado |
|---|---|
| `SmartCapabilities.exe` da raiz | `c2aab2c4863d70366c5b2c9d1cad25d653c6e0c2c3e1a8677669ead3b97a7a71` |
| `dist/SmartCapabilities/SmartCapabilities.exe` | `a49b29b3a67636d6603495274596f86408c13c1912ed3e8052e32c7da34330d9` |
| `SmartCapabilities_Candidato_TCC_20261023_v4.zip` | `7f981b3a82d40f3e72790dfa8049a515ea51eb2428f6f03be274b834f15b19ce` |
| Banco original `smart_capabilities.db` | `62dc7b910ba26d48fe95cf85879ec30ee2c9f8be7f0e9a2922de727c4285e011` |
| Banco demonstrativo original | `3a797247ae0514044eb7fe0f0ba60a49aaebf9b17bcf54254103b44cccad3e9a` |

Nenhum arquivo do projeto original foi editado nesta preparação. As cópias da distribuição e seus testes foram mantidos no caminho de destino. `INVENTARIO_ARQUIVOS.txt` lista os arquivos empacotados; `MANIFEST_SHA256.txt` registra os hashes por arquivo.


## Complemento da validação — 24/10/2026

### Instalação limpa e dependências

A distribuição foi copiada para uma pasta temporária isolada, sem reaproveitar .venv; a cópia inicial tinha 36 arquivos e não continha ambiente virtual. A criação de uma .venv com Python 3.14.3 foi concluída após redirecionar os diretórios temporários para dentro da cópia. A tentativa de usar py -3.13 falhou com Acesso negado ao executável WindowsApps. A instalação de requirements.txt não foi concluída: pip não resolveu fastapi porque a conexão ao índice falhou com [Errno 11001] getaddrinfo failed. Nenhuma versão ou dependência foi alterada. Assim, a instalação limpa permanece pendente; a falha observada foi de DNS/rede deste ambiente, não evidência de defeito nas versões declaradas.

### Porta, servidor e HTTP

As consultas a Get-NetTCPConnection e netstat -ano não identificaram listener na porta 8000. A tentativa de identificar o proprietário via CIM falhou com Acesso a um recurso CIM não estava disponível para o cliente; o probe TCP local retornou 10013 (acesso negado). Portanto não foi possível identificar com segurança um processo em 8000.

A porta alternativa 8013 aceitou um probe de bind local, mas uma única instância Uvicorn iniciada a partir da cópia temporária não ficou acessível por HTTP. A tentativa de GET http://127.0.0.1:8013/ falhou antes de receber status HTTP, com Foi feita uma tentativa de acesso a um soquete de uma maneira que é proibida pelas permissões de acesso. (127.0.0.1:8013). Não houve status HTTP e nenhum endpoint pode ser declarado testado/aprovado. A instância que foi iniciada nesta verificação foi encerrada pelo próprio processo de validação; nenhum processo desconhecido foi encerrado.

### Ollama e interface visual

ollama --version informou cliente 0.40.10. ollama list não alcançou 127.0.0.1:11434 e recebeu erro de socket proibido; não foi possível verificar modelos instalados nem executar pergunta interpretativa ou factual no servidor real. Os 17 testes automatizados incluem somente mocks e fallback em banco isolado, não uma conversa real com Ollama.

A revisão visual permanece pendente: a aplicação não ficou acessível por HTTP neste ambiente e a ferramenta de navegador não conseguiu determinar a URL atual com confiança suficiente. Não foram aprovados carregamento, navegação, gráficos, formulário, teclado, responsividade, console/CDN ou fallback visual.

### Suíte repetida e preservação

Na cópia temporária, python -m unittest discover -p "test_*.py" -v executou 17 testes e todos passaram em 9,338 s. A execução foi com C:\Python314\python.exe, fora da .venv recém-criada, porque a instalação de dependências falhou; os módulos disponíveis no ambiente do host foram usados. node --check .\frontend\js\app.js passou. A compilação sintática de 11 módulos Python passou. Os testes automatizados de escrita usaram SQLite temporário isolado.

Nenhuma correção de código foi necessária ou aplicada. Nenhum arquivo do projeto original, banco de produção, executável, build, dist, backup anterior, ZIP candidato v4 ou extração foi alterado. Nenhum EXE ou ZIP foi gerado. O relatório, inventário e manifesto da distribuição foram atualizados somente para registrar este resultado; o manifesto SHA-256 foi regenerado e deve ser usado no lugar do anterior.

### Conclusão atualizada

VALIDADO COM PENDÊNCIAS. O código copiado passa na suíte e nas verificações estáticas, mas a instalação limpa, os testes HTTP reais, o Ollama real e a revisão visual não foram concluídos por restrições de DNS/socket e da ferramenta de navegador deste ambiente. A distribuição ainda não tem evidência suficiente para ser declarada funcional em uma instalação limpa. Repetir a validação em Windows com acesso normal ao índice de pacotes, loopback local e navegador disponível; manter os testes de escrita em banco descartável.

## Reteste ambiental — 24/10/2026

### Resultados por etapa

- **Pip e instalação limpa — REPROVADA neste ambiente.** Comando: pip config list (saída filtrada para nomes das opções, sem valores). Nenhuma opção foi configurada. Resolve-DnsName pypi.org -Type A retornou “Acesso negado”. Em razão da restrição de rede/política, não repeti downloads nem tentei contornar o bloqueio. A cópia isolada começou com 36 arquivos e sem .venv; a instalação de requirements.txt não foi executada nesta rodada. A tentativa anterior de instalação falhou com getaddrinfo failed. Python disponível: 3.14.3 em C:\Python314; py -3.13 continua com acesso negado ao executável WindowsApps, conforme registrado na rodada anterior.
- **Portas e loopback — REPROVADA para conectividade HTTP.** netstat -ano -p tcp não mostrou entradas para 8000, 8013 ou 11434. Get-NetTCPConnection falhou ao consultar o provedor CIM (“Acesso a um recurso CIM não estava disponível para o cliente”), então não foi possível identificar proprietários pela API do Windows. Bind local em 127.0.0.1 nas portas 8013, 8021 e 8031 foi aceito. Uma instância foi iniciada somente na cópia temporária, em 127.0.0.1:8013. A tentativa de GET http://127.0.0.1:8013/ falhou antes de retornar status HTTP: “Foi feita uma tentativa de acesso a um soquete de uma maneira que é proibida pelas permissões de acesso. (127.0.0.1:8013)”. Nenhuma rota recebeu código HTTP. A sessão Uvicorn iniciada nesta rodada foi encerrada por Ctrl+C; nenhum processo desconhecido foi encerrado.
- **Suíte Python — APROVADA.** Na cópia temporária: python -m unittest discover -p "test_*.py" -v; 17 testes passaram em 9,980 s. A execução usou o Python global do host e dependências nele disponíveis, não a .venv, pois DNS bloqueou a instalação.
- **JavaScript — APROVADA.** node --check .\frontend\js\app.js concluiu com exit code 0.
- **Sintaxe Python — APROVADA.** compile() sobre 11 arquivos Python de primeiro nível concluiu sem erro.
- **Ollama real — NÃO EXECUTADA.** A tentativa de GET http://127.0.0.1:11434/api/tags foi bloqueada pelo mesmo erro de socket proibido, sem status HTTP. Não houve prompt real nem inspeção de modelos; mocks da suíte não são integração real.
- **Revisão visual — NÃO EXECUTADA.** O servidor não pôde ser acessado por HTTP. O inventário CUA não mostrou uma aba do navegador in-app; não foram observadas telas, console ou recursos da interface.
- **Alterações de produto — APROVADA.** Nenhum código ou dependência foi modificado. O banco real e os artefatos preservados não foram usados para escrita.

### Conclusão desta rodada

**VALIDADO COM PENDÊNCIAS.** Testes automatizados e verificações sintáticas passaram na cópia temporária. Instalação limpa, rotas HTTP, Ollama real e revisão visual continuam pendentes por restrições de DNS/socket deste ambiente. Para concluir a qualificação de compartilhamento, repetir no Windows com acesso ao índice de pacotes e loopback local habilitado pela política do ambiente; não é recomendável declarar instalação/HTTP/visual aprovados com os resultados atuais.
