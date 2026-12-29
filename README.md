# Isa • bot de vendas para Telegram

Teste local em Python 3.10 ou superior. Use um bot de desenvolvimento. O programa consome as atualizações via long polling e ignora outras contas depois de configurar seu ID. Ele encerra se detectar um webhook, sem removê-lo. Mantenha uma única instância ligada.

## 1. Faça o Telegram responder

Extraia a pasta bot-vendas na raiz do repositório. Abra o PowerShell nessa raiz. Os comandos abaixo criam um ambiente isolado e dispensam a ativação de scripts.

~~~powershell
Set-Location bot-vendas
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
~~~

No Linux ou macOS, use os comandos equivalentes e edite o arquivo .env no seu editor.

~~~bash
cd bot-vendas
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
~~~

Preencha TELEGRAM_TOKEN com o token do BotFather. Deixe TELEGRAM_USER_ID e OPENAI_API_KEY vazios neste primeiro teste. Salve como .env, sem a extensão .txt. Não compartilhe esse arquivo. Confira com git check-ignore .env se o Git está ignorando as credenciais. Variáveis já definidas no terminal têm prioridade sobre o arquivo.

Inicie no PowerShell com `.\.venv\Scripts\python.exe bot.py` ou no Linux/macOS com `.venv/bin/python bot.py`. Se usar um ambiente Python já ativado com as dependências, basta executar `python bot.py`.

Ao ver “Conectado a @...”, abra o bot no Telegram e envie /start em conversa privada. O bot retorna o seu ID numérico do Telegram, diferente do token. Enquanto o ID estiver em branco, qualquer pessoa pode consultar apenas o próprio ID com /start ou /id. Nenhuma mensagem é enviada à IA nessa etapa.

## 2. Ative o teste privado

Pare com Ctrl+C. Preencha TELEGRAM_USER_ID com o número recebido na sua conversa. Reinicie e envie /catalogo. Confira se aparece “Brisa • R$ 89,90”. Essa etapa dispensa a chave da IA.

Para ativar conversas livres, cadastre a chave em OPENAI_API_KEY e reinicie. Obtenha sua chave em https://platform.openai.com/api-keys e verifique o faturamento da API. O modelo padrão é gpt-5.4-mini. Se precisar alterá-lo, selecione um modelo com suporte à Responses API e a saídas estruturadas por JSON Schema.

Teste em sequência.

1. “Quero dar um perfume de até R$ 100 de presente.”
2. “Ela prefere algo cítrico. Qual você indica?” Confira se a resposta respeita o orçamento e mostra o cartão do Brisa.
3. “Consegue fazer por R$ 50?” Confira se a assistente evita prometer desconto.
4. Use /limpar para zerar o contexto local. O comando não remove mensagens do Telegram.

## 3. Personalize

- Em catalogo.json, troque os itens fictícios pelos seus. Cada id deve ser único, com letras minúsculas sem acentos, números, hífen ou sublinhado. Use 8990 para R$ 89,90. Mantenha o catálogo pequeno, pois ele é enviado inteiro a cada consulta.
- Em personalidade.txt, defina o nome da assistente e a forma de conversar. Reinicie após editar.
- Em bot.py, o método atender trata comandos e mensagens, perguntar chama a IA e cartao formata o preço. Se mudar o nome, ajuste também a saudação em atender.
- Para executar os testes sem chaves nem internet, use `.\.venv\Scripts\python.exe -m unittest -v` ou `.venv/bin/python -m unittest -v`. Mensagens simuladas de erro fazem parte dos testes. Confira o resultado final OK.

## Limites e diagnóstico

O protótipo só recomenda produtos por texto para uma conta. Não reserva estoque, aceita pagamentos nem cria pedidos. O catálogo e as últimas seis trocas de texto ficam no contexto da IA. A memória local é apagada ao reiniciar. As mensagens de texto livre são enviadas à OpenAI com store=false. Use dados fictícios, sem informações pessoais ou bancárias. O texto gerado ainda pode conter erros. Antes de abrir ao público, implemente limites de uso, contexto isolado por cliente e validação das condições comerciais no servidor.

| Sintoma | O que verificar |
| --- | --- |
| Telegram 401 ou 404 | Confira o token, sem aspas extras nem o prefixo bot. |
| Telegram 409 | Verifique se existe outro processo usando o mesmo bot. |
| Sem resposta | Confira se o terminal está aberto, o chat é privado e o ID é o da sua conta. |
| OpenAI 401 | Confira a chave de API e o projeto. |
| OpenAI 400 ou 404 | Confira o modelo, acesso e suporte ao formato de resposta. |
| OpenAI 429 | Confira saldo e limites do projeto. |
| Apenas /start funciona | Preencha TELEGRAM_USER_ID, salve e reinicie. |

Documentação oficial do Telegram em https://core.telegram.org/bots/api e da OpenAI em https://developers.openai.com/api/docs/quickstart.
