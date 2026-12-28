# Guia de instalação e solução de problemas

## Instalação inicial

1. Extraia a distribuição sem separar os arquivos e pastas.
2. Instale Python 3.13 x64 (recomendado; Python 3.10+ pode ser compatível) se ainda não estiver disponível no Windows.
3. Execute `INICIAR_SISTEMA.bat`. O BAT cria `.venv` nessa pasta e instala as dependências da aplicação nesse ambiente, sem instalá-las globalmente. A instalação inicial exige Internet.
4. O servidor abre somente em `127.0.0.1:8000`. Não altere o host para `0.0.0.0`.

O runtime presente no projeto de desenvolvimento não foi copiado: a auditoria confirmou que suas bibliotecas estavam sendo carregadas do perfil do usuário Windows, fora da pasta runtime. Isso não seria um runtime portátil confiável para outro computador.

## Sem Ollama

Nada adicional é necessário. Consultas factuais suportadas continuam consultando o banco; perguntas interpretativas recebem uma resposta de fallback local claramente identificada. O fallback não é um LLM.

## Com Ollama

Instale Ollama pela página oficial e instale o modelo manualmente se necessário. O padrão é `qwen2.5:1.5b`; confirme o nome com `ollama list`. Defina `OLLAMA_MODEL` e `OLLAMA_TIMEOUT` no PowerShell antes de iniciar o BAT. O timeout padrão é 30 segundos; respostas do LLM são limitadas a 256 tokens.

## Diagnóstico

- **A porta 8000 já está em uso:** não inicia um segundo servidor. Confira se é uma instância anterior e acesse-a, ou encerre-a com Ctrl+C na janela correspondente.
- **Erro ao criar `.venv`:** confirme que Python 3.13 x64 (ou 3.10+) e o launcher `py` estão instalados e acessíveis.
- **Falha ao instalar dependências:** confirme a conexão à Internet e espaço livre; a instalação é isolada em `.venv`.
- **A interface abre sem ícones ou gráficos:** a página carrega Lucide, Chart.js e fontes do Google por CDN. Verifique a conexão com esses serviços.
- **Copiloto indica Ollama indisponível:** confirme que `ollama list` mostra o modelo e que `Invoke-RestMethod http://127.0.0.1:11434/api/version` responde. Nenhum modelo é baixado automaticamente.
- **Banco demonstrativo modificado:** alterações são gravadas no banco local desta pasta. Faça backup manual antes de reutilizá-lo; a distribuição original permanece na pasta compartilhada.

## Testes

Rode a suíte a partir da pasta extraída. Os testes de escrita usam SQLite temporário. O relatório da cópia está em `RELATORIO_TESTES_DISTRIBUICAO.md`.
