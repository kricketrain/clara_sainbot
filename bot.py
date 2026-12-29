"""Protótipo local. Conversas privadas e uma única conta de teste."""
import json
import os
import re
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent


def ler_catalogo():
    itens = json.loads((BASE / "catalogo.json").read_text(encoding="utf-8-sig"))
    catalogo = {}
    if not isinstance(itens, list) or not 1 <= len(itens) <= 30:
        raise ValueError("Use de 1 a 30 itens neste protótipo.")
    for item in itens:
        codigo = item["id"]
        if not re.fullmatch(r"[a-z0-9_-]{1,40}", codigo) or codigo in catalogo or codigo == "nenhum":
            raise ValueError("ID de produto inválido ou repetido.")
        if type(item["preco_centavos"]) is not int or item["preco_centavos"] <= 0:
            raise ValueError("Use preços inteiros positivos em centavos.")
        if not item["nome"].strip() or not item["descricao"].strip():
            raise ValueError("Preencha nome e descrição.")
        catalogo[codigo] = item
    if len(mostrar(catalogo)) > 3500:
        raise ValueError("Encurte os nomes e as descrições do catálogo.")
    return catalogo


def cartao(item):
    reais, centavos = divmod(item["preco_centavos"], 100)
    return f"{item['nome']} • R$ {reais},{centavos:02d}"


def mostrar(catalogo):
    return "\n\n".join(cartao(i) + "\n" + i["descricao"] for i in catalogo.values())


def montar_resposta(dados, catalogo):
    if dados.get("status") != "completed":
        raise ValueError("Resposta incompleta.")
    partes = [p for item in dados["output"] if item.get("type") == "message"
              for p in item["content"] if p.get("type") == "output_text"]
    if len(partes) != 1:
        raise ValueError("Resposta indisponível.")
    resultado = json.loads(partes[0]["text"])
    codigo = resultado["produto"]
    mensagem = resultado["mensagem"].strip()
    if codigo != "nenhum" and codigo not in catalogo:
        raise ValueError("Produto desconhecido.")
    # Barreiras simples para o protótipo. Os preços dos cartões sempre vêm do catálogo.
    if not mensagem or len(mensagem) > 900 or re.search(r"\d|[$%€£]|\breais\b|https?://", mensagem, re.I):
        return cartao(catalogo[codigo]) if codigo in catalogo else mostrar(catalogo)
    if codigo in catalogo:
        mensagem += "\n\n" + cartao(catalogo[codigo])
    return mensagem


class Bot:
    def __init__(self, cliente, token, usuario, chave, modelo):
        self.http = cliente
        self.url = "https://api.telegram.org/bot" + token + "/"
        self.usuario = usuario
        self.chave = chave
        self.modelo = modelo
        self.historico = []
        self.catalogo = ler_catalogo()
        self.instrucoes = (BASE / "personalidade.txt").read_text(encoding="utf-8-sig")

    def telegram(self, metodo, **campos):
        r = self.http.post(self.url + metodo, json=campos, timeout=40)
        r.raise_for_status()
        return r.json()["result"]

    def verificar(self):
        conta = self.telegram("getMe")
        if self.telegram("getWebhookInfo")["url"]:
            raise SystemExit("Webhook ativo. Use um bot de teste separado. Nada foi alterado.")
        print(f"Conectado a @{conta['username']}. Envie /start no privado.", flush=True)

    def perguntar(self, texto):
        entrada = {"role": "user", "content": texto}
        esquema = {
            "type": "object",
            "properties": {
                "mensagem": {"type": "string"},
                "produto": {"type": "string", "enum": ["nenhum", *self.catalogo]},
            },
            "required": ["mensagem", "produto"],
            "additionalProperties": False,
        }
        r = self.http.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": "Bearer " + self.chave},
            json={
                "model": self.modelo, "store": False, "max_output_tokens": 800,
                "instructions": self.instrucoes + "\nCatálogo em JSON\n" +
                                json.dumps(self.catalogo, ensure_ascii=False),
                "input": [*self.historico, entrada],
                "text": {"format": {"type": "json_schema", "name": "vendas",
                                    "strict": True, "schema": esquema}},
            }, timeout=35,
        )
        r.raise_for_status()
        saida = montar_resposta(r.json(), self.catalogo)
        self.historico = [*self.historico, entrada, {"role": "assistant", "content": saida}][-12:]
        return saida

    def atender(self, msg):
        chat = msg.get("chat", {})
        if chat.get("type") != "private" or msg.get("from", {}).get("is_bot"):
            return
        uid = msg["from"]["id"]
        texto = msg.get("text", "").strip()
        comando = texto.split("@")[0].split(" ")[0].lower()

        def enviar(resposta):
            self.telegram("sendMessage", chat_id=chat["id"], text=resposta)

        if not self.usuario:
            if comando in ("/start", "/id"):
                enviar(f"Telegram conectado! Seu ID é {uid}. Se você administra o bot, "
                       "copie esse número para TELEGRAM_USER_ID no .env e reinicie.")
            return
        if uid != self.usuario:
            return
        if comando in ("/start", "/id"):
            enviar(f"Oi! Sou a Isa, assistente virtual da loja de teste. Seu ID é {uid}. "
                   "Use /catalogo para ver os produtos ou /limpar para apagar o contexto local.")
        elif comando == "/catalogo":
            enviar(mostrar(self.catalogo))
        elif comando == "/limpar":
            self.historico.clear()
            enviar("Apaguei o contexto local. Podemos começar de novo!")
        elif not texto or texto.startswith("/") or len(texto) > 1500:
            enviar("Envie um texto de até 1500 caracteres ou use /catalogo.")
        elif not self.chave:
            enviar("Telegram funcionando. Para conversar com IA, configure OPENAI_API_KEY "
                   "e reinicie. Já dá para testar /catalogo.")
        else:
            self.telegram("sendChatAction", chat_id=chat["id"], action="typing")
            try:
                resposta = self.perguntar(texto)
            except httpx.HTTPStatusError as erro:
                print("OpenAI HTTP", erro.response.status_code, flush=True)
                resposta = "Não consegui consultar a IA. Confira o terminal ou use /catalogo."
            except (httpx.RequestError, ValueError, KeyError, TypeError, AttributeError):
                print("OpenAI indisponível ou resposta inesperada.", flush=True)
                resposta = "Não consegui responder agora. Tente de novo ou envie /catalogo."
            enviar(resposta)

    def executar(self):
        self.verificar()
        offset = 0
        while True:
            try:
                lote = self.telegram("getUpdates", timeout=25, offset=offset,
                                     allowed_updates=["message"])
                for evento in lote:
                    offset = evento["update_id"] + 1
                    self.atender(evento.get("message", {}))
            except httpx.HTTPStatusError as erro:
                codigo = erro.response.status_code
                if codigo in (401, 404, 409):
                    raise SystemExit(f"Telegram HTTP {codigo}. Confira o token e se há outro processo.")
                print("Telegram HTTP", codigo, flush=True)
                time.sleep(5)
            except httpx.RequestError:
                print("Falha de rede no Telegram. Tentando novamente.", flush=True)
                time.sleep(5)


def main():
    load_dotenv(BASE / ".env", encoding="utf-8-sig")
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    uid = os.getenv("TELEGRAM_USER_ID", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise SystemExit("Preencha TELEGRAM_TOKEN no arquivo .env ao lado de bot.py.")
    if uid and (not uid.isdecimal() or int(uid) <= 0):
        raise SystemExit("Use o ID numérico recebido com /start em TELEGRAM_USER_ID.")
    with httpx.Client() as cliente:
        bot = Bot(cliente, token, int(uid or 0), os.getenv("OPENAI_API_KEY", "").strip(),
                  os.getenv("OPENAI_MODEL") or "gpt-5.4-mini")
        bot.executar()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Bot encerrado.")
    except httpx.HTTPStatusError as erro:
        raise SystemExit(f"Telegram HTTP {erro.response.status_code}. Confira o token.") from None
    except httpx.RequestError:
        raise SystemExit("Confira a conexão com api.telegram.org.") from None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise SystemExit("Confira catalogo.json, personalidade.txt e a configuração local.") from None
