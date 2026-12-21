import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from leitor_placa.atuador import AtuadorSimulado, criar_atuador
from leitor_placa.decisao import MotorDecisao
from leitor_placa.placas import (Autorizacao, Leitura, carregar_autorizadas,
                                 formato, normalizar, valida)
from leitor_placa.registro import RegistroCsv

HOJE = date(2026, 12, 20)
AUT = {
    "ABC1D23": Autorizacao("Bloco A apto 101"),
    "XYZ9876": Autorizacao("Bloco B apto 204"),
    "VIS1T23": Autorizacao("Visitante apto 101", validade=date(2026, 12, 19)),
    "VIS2T34": Autorizacao("Visitante apto 204", validade=date(2026, 12, 31)),
}


def motor(**kw):
    return MotorDecisao(dict(AUT), hoje=HOJE, **kw)


def ler(m, placa, conf=0.95, t=0.0, sentido="entrada"):
    return m.processar(Leitura(placa, conf, t, sentido))


class TestPlacas(unittest.TestCase):
    def test_normalizar_hifen_minuscula_espaco(self):
        self.assertEqual(normalizar(" abc-1d23 "), "ABC1D23")
        self.assertEqual(normalizar("xyz 9876"), "XYZ9876")
        self.assertEqual(normalizar(None), "")

    def test_formatos(self):
        self.assertEqual(formato("ABC1D23"), "mercosul")
        self.assertEqual(formato("ABC1234"), "antiga")
        for invalida in ("ABC1D2", "AB12345", "ABC12D3", "1234ABC", "", "ABC1D234"):
            self.assertFalse(valida(invalida), invalida)

    def test_carregar_autorizadas_com_unidade_e_validade(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         encoding="utf-8") as fh:
            fh.write("# moradores\nabc-1d23 ; Bloco A apto 101\n"
                     "VIS2T34 ; Visitante apto 204 ; visitante ate 2026-12-31\n"
                     "PLACA-LIXO ; Bloco Z\n\n")
            caminho = fh.name
        aut = carregar_autorizadas(caminho)
        self.assertEqual(set(aut), {"ABC1D23", "VIS2T34"})
        self.assertEqual(aut["ABC1D23"].unidade, "Bloco A apto 101")
        self.assertEqual(aut["VIS2T34"].validade, date(2026, 12, 31))


class TestDecisao(unittest.TestCase):
    def test_abre_apos_3_confirmacoes(self):
        m = motor()
        self.assertFalse(ler(m, "ABC1D23", t=0).abrir)
        self.assertFalse(ler(m, "abc-1d23", t=1).abrir)
        d = ler(m, "ABC1D23", t=2)
        self.assertTrue(d.abrir)
        self.assertEqual(d.unidade, "Bloco A apto 101")

    def test_nao_cadastrada_nunca_abre(self):
        m = motor()
        for t in range(5):
            d = ler(m, "QQQ1Q11", t=t * 100)
        self.assertFalse(d.abrir)
        self.assertEqual(d.motivo, "nao_cadastrada")

    def test_confianca_baixa_zera_sequencia(self):
        m = motor()
        ler(m, "ABC1D23", t=0)
        ler(m, "ABC1D23", t=1)
        self.assertEqual(ler(m, "ABC1D23", conf=0.50, t=2).motivo, "confianca_baixa")
        self.assertFalse(ler(m, "ABC1D23", t=3).abrir)  # recomeçou do 1

    def test_leitura_invalida_e_outra_placa_zeram(self):
        m = motor()
        ler(m, "ABC1D23", t=0)
        ler(m, "ABC1D23", t=1)
        self.assertEqual(ler(m, "ABC1D2", t=2).motivo, "placa_invalida")
        ler(m, "ABC1D23", t=3)
        ler(m, "ABC1D23", t=4)
        ler(m, "XYZ9876", t=5)  # troca de placa zera a do morador A
        self.assertFalse(ler(m, "ABC1D23", t=6).abrir)

    def test_cooldown_nao_reabre(self):
        m = motor(cooldown_s=60)
        for t in (0, 1, 2):
            d = ler(m, "ABC1D23", t=t)
        self.assertTrue(d.abrir)
        # saída imediata cai no cooldown; depois dele, abre
        for t in (10, 11, 12):
            d = ler(m, "ABC1D23", t=t, sentido="saida")
        self.assertEqual(d.motivo, "cooldown")
        for t in (100, 101, 102):
            d = ler(m, "ABC1D23", t=t, sentido="saida")
        self.assertTrue(d.abrir)

    def test_anti_passback(self):
        m = motor(cooldown_s=0)
        for t in (0, 1, 2):
            ler(m, "ABC1D23", t=t)  # entrou
        d = ler(m, "ABC1D23", t=10)  # tenta entrar de novo sem sair
        self.assertFalse(d.abrir)
        self.assertEqual(d.motivo, "anti_passback")
        for t in (20, 21, 22):
            d = ler(m, "ABC1D23", t=t, sentido="saida")
        self.assertTrue(d.abrir)  # saiu
        for t in (30, 31, 32):
            d = ler(m, "ABC1D23", t=t)
        self.assertTrue(d.abrir)  # pode entrar outra vez

    def test_visitante_validade(self):
        m = motor(cooldown_s=0)
        d = ler(m, "VIS1T23", t=0)  # venceu ontem
        self.assertEqual(d.motivo, "validade_vencida")
        for t in (10, 11, 12):
            d = ler(m, "VIS2T34", t=t)  # visitante vigente
        self.assertTrue(d.abrir)

    def test_atuador_padrao_e_simulado(self):
        a = criar_atuador({})
        self.assertIsInstance(a, AtuadorSimulado)
        a.pulsar()
        self.assertEqual(a.pulsos, 1)
        with self.assertRaises(ValueError):
            criar_atuador({"modo": "http"})  # sem URL não aciona nada

    def test_registro_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            caminho = os.path.join(tmp, "eventos.csv")
            r = RegistroCsv(caminho)
            r.registrar("ABC1D23", 0.93, True, "aberta", "Bloco A apto 101", "entrada")
            r.fechar()
            with open(caminho, encoding="utf-8") as fh:
                linhas = fh.read().strip().splitlines()
            self.assertEqual(len(linhas), 2)
            self.assertIn("ABC1D23,Bloco A apto 101,entrada", linhas[1])


if __name__ == "__main__":
    unittest.main()
