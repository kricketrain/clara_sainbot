import json
import unittest
import httpx
from bot import Bot


class TestBot(unittest.TestCase):
    def setUp(self):
        self.respostas = []
        self.chamadas = []
        self.item = "brisa"
        self.fala = "A Brisa é leve e cítrica, boa pra quem prefere algo suave."
        self.status = 200
        self.webhook = ""
        self.http = httpx.Client(transport=httpx.MockTransport(self.simular))
        self.addCleanup(self.http.close)
        self.bot = Bot(self.http, "123:teste", 42, "simulada", "modelo")

    def simular(self, req):
        corpo = json.loads(req.content)
        if req.url.host == "api.openai.com":
            self.chamadas.append(corpo)
            self.assertEqual(req.headers["Authorization"], "Bearer simulada")
            self.assertFalse(corpo["store"])
            self.assertEqual(corpo["text"]["format"]["type"], "json_schema")
            texto = json.dumps({"mensagem": self.fala, "produto": self.item})
            dados = {"status": "completed", "output": [{"type": "reasoning"},
                     {"type": "message", "content": [{"type": "output_text", "text": texto}]}]}
            return httpx.Response(self.status, json=dados)
        self.assertEqual(req.url.host, "api.telegram.org")
        self.assertNotIn("Authorization", req.headers)
        metodo = req.url.path.split("/")[-1]
        if metodo == "sendMessage":
            self.respostas.append(corpo["text"])
        retorno = {"getMe": {"username": "teste_bot"}, "getWebhookInfo": {"url": self.webhook}}
        return httpx.Response(200, json={"ok": True, "result": retorno.get(metodo, True)})

    def enviar(self, texto, uid=42, tipo="private"):
        self.bot.atender({"from": {"id": uid}, "chat": {"id": uid, "type": tipo}, "text": texto})

    def test_sem_id(self):
        self.bot.usuario = 0
        self.enviar("/start")
        self.enviar("oi")
        self.assertIn("42", self.respostas[0])
        self.assertEqual(len(self.respostas), 1)
        self.assertFalse(self.chamadas)

    def test_restrito(self):
        self.enviar("Olá", uid=43)
        self.enviar("Olá", tipo="group")
        self.assertFalse(self.chamadas)
        self.assertFalse(self.respostas)

    def test_sem_chave(self):
        self.bot.chave = ""
        self.enviar("/catalogo")
        self.enviar("Oi!")
        self.assertIn("R$ 89,90", self.respostas[0])
        self.assertIn("OPENAI_API_KEY", self.respostas[1])
        self.assertFalse(self.chamadas)

    def test_recomendacao_memoria(self):
        self.enviar("Tenho até cem reais")
        self.assertIn("Brisa • R$ 89,90", self.respostas[-1])
        self.enviar("E o mais leve?")
        self.assertEqual(len(self.chamadas[-1]["input"]), 3)
        self.enviar("/limpar")
        self.enviar("Oi")
        self.assertEqual(len(self.chamadas[-1]["input"]), 1)

    def test_preco(self):
        self.fala = "Custa R$ 2,00!"
        self.enviar("Preço?")
        self.assertEqual(self.respostas[-1], "Brisa • R$ 89,90")

    def test_produto_invalido(self):
        self.item = "desconhecido"
        self.enviar("Outra opção?")
        self.assertIn("/catalogo", self.respostas[-1])
        self.assertFalse(self.bot.historico)

    def test_erro_api(self):
        self.status = 429
        self.enviar("Oi")
        self.assertIn("/catalogo", self.respostas[-1])
        self.assertFalse(self.bot.historico)

    def test_webhook(self):
        self.webhook = "https://example.org/webhook"
        with self.assertRaises(SystemExit):
            self.bot.verificar()

    def test_polling(self):
        chamadas = []
        def responder(req):
            metodo = req.url.path.split("/")[-1]
            if metodo == "getUpdates":
                chamadas.append(json.loads(req.content)["offset"])
                if len(chamadas) > 1:
                    raise KeyboardInterrupt()
                msg = {"from": {"id": 42}, "chat": {"type": "private", "id": 42}, "text": "/start"}
                return httpx.Response(200, json={"ok": True, "result": [{"update_id": 12, "message": msg}]})
            return self.simular(req)
        with httpx.Client(transport=httpx.MockTransport(responder)) as cliente:
            self.bot.http = cliente
            with self.assertRaises(KeyboardInterrupt):
                self.bot.executar()
        self.assertEqual(chamadas, [0, 13])
        self.assertIn("Isa", self.respostas[0])
