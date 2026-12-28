# Smart Capabilities — pacote para compartilhamento

**Centro Universitário Fundação Santo André — FAENG**  
*Trabalho de Conclusão de Curso — Bacharelado em Engenharia de Computação (2026)*  
**Autores:** Guilherme Belote Lima da Silva, Marcos Roberto dos Santos Junior e Vinicius Santos Barboza  
**Orientadora:** Profa. Dra. Marilda Fátima Souza Da Silva

Aplicação acadêmica para gestão de capacidade em projetos de software, com backend FastAPI, interface web, previsão de prazo e risco, planejamento heurístico, Kanban, Process Mining e Copiloto opcional com Ollama.

## Requisitos

- Windows x64.
- Python 3.13 x64 recomendado; Python 3.10 ou superior pode funcionar conforme a disponibilidade de wheels das dependências.
- Internet na primeira inicialização para instalar dependências na pasta `.venv` local. A aplicação não instala nada globalmente.
- Porta local 8000 livre.
- A interface carrega Chart.js, Lucide e fontes do Google por CDN. Sem conexão com os CDNs, algumas fontes, ícones ou gráficos podem não carregar. O pacote não é totalmente offline.
- Ollama é opcional e não é necessário para iniciar o sistema.

## Iniciar no Windows

1. Extraia a pasta inteira para um diretório no qual seu usuário possa gravar arquivos.
2. Execute `INICIAR_SISTEMA.bat`. Na primeira execução, ele cria `.venv` dentro desta pasta e instala `requirements.txt` nesse ambiente isolado.
3. Aguarde o navegador abrir. Se não abrir, acesse [http://127.0.0.1:8000](http://127.0.0.1:8000).
4. Para encerrar, pressione `Ctrl+C` na janela do servidor.

O backend escuta somente em `127.0.0.1`; não use port forwarding nem altere o endereço para `0.0.0.0`. O lançador detecta a porta ocupada e não inicia uma segunda instância.

### Execução manual

No PowerShell, dentro desta pasta:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\launcher_no_exe.py
```

As gravações feitas pela interface ficam no arquivo local `smart_capabilities.db`, que contém inicialmente somente o banco demonstrativo. Faça uma cópia desse arquivo antes de compartilhar a pasta novamente ou antes de qualquer reset manual.

## Banco e privacidade

O banco que acompanha o pacote foi copiado de `smart_capabilities_demo.db` e renomeado para `smart_capabilities.db`. Ele mantém o esquema e oito colaboradores de exemplo; não contém projetos, tarefas, eventos ou previsões. O banco de desenvolvimento, que contém registros de projetos e tarefas, não foi incluído. Cada pessoa deve manter sua própria cópia extraída da distribuição.

Esta cópia usa SQLite, único banco incluído e validado. O pacote não inclui o driver PostgreSQL; não configure `DATABASE_URL` para a distribuição compartilhada.

## Copiloto e Ollama (opcional)

Consultas factuais suportadas sobre colaboradores, projetos e tarefas usam consultas SQL ao banco configurado; o modelo não fornece esses nomes ou relações. Para perguntas interpretativas, o sistema tenta usar o serviço Ollama local. Se Ollama estiver desligado ou o modelo faltar, o aplicativo identifica a indisponibilidade e apresenta o fallback analítico estruturado. Esse fallback não é uma resposta generativa de um modelo de linguagem.

1. Instale Ollama pela [página oficial para Windows](https://ollama.com/download/windows) e inicie o serviço.
2. Verifique o serviço e os modelos instalados:

   ```powershell
   ollama --version
   ollama list
   Invoke-RestMethod http://127.0.0.1:11434/api/version
   ```

3. O padrão do projeto é `qwen2.5:1.5b`. Se ele não estiver instalado e você quiser usar o Copiloto generativo, instale-o manualmente com `ollama pull qwen2.5:1.5b`. O projeto nunca baixa modelos automaticamente.
4. Na mesma sessão PowerShell em que iniciar o BAT, configure:

   ```powershell
   $env:OLLAMA_MODEL = "qwen2.5:1.5b"
   $env:OLLAMA_TIMEOUT = "30"
   .\INICIAR_SISTEMA.bat
   ```

   `OLLAMA_MODEL` pode receber o nome exato de outro modelo listado por `ollama list`, por exemplo `qwen3.5:4b`. Se não for definida, o backend usa `qwen2.5:1.5b`. `OLLAMA_TIMEOUT` define o limite da chamada em segundos (padrão 30). A geração limita a resposta a 256 tokens e pede resposta breve em português brasileiro, sem revelar raciocínio interno.

Para verificar a geração, faça uma pergunta interpretativa no Copiloto, como “Explique em poucas frases como o sistema apoia o planejamento”. Para verificar a consulta factual independente do LLM, pergunte “Pode trazer os nomes dos funcionários?”.

## Recursos e limitações

- As métricas de ML são as do modelo serializado incluído; não foram recalculadas nem ajustadas para esta distribuição.
- Process Mining inclui o log sintético do projeto e os arquivos públicos documentados em `dados_externos/`. O CSV BPI é grande (aprox. 97 MB) e a tela carrega uma amostra de 25.000 eventos.
- Há recursos CDN, então não se promete funcionamento totalmente offline.
- Os testes automatizados chamam funções e usam SQLite temporário para gravações; isso não equivale a uma revisão visual completa em outros computadores nem a validação de endpoints por HTTP.
- Consulte `GUIA_INSTALACAO.md`, `VERSAO.txt` e `RELATORIO_TESTES_DISTRIBUICAO.md` para detalhes desta cópia.

## Testes automatizados

Com as dependências instaladas:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -p "test_*.py" -v
node --check .\frontend\js\app.js
```

Os testes de persistência criam uma base SQLite temporária e a removem ao final.


