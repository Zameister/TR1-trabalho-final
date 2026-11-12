"""Experimento reproduzível de recepção com ruído gaussiano.

Executar com: python -B experimento_ruido.py
O experimento usa o simulador integrado e não grava arquivos.
"""

import random

import Simulador


MENSAGEM = "Olá, mundo!"
REPETICOES = 40
SEMENTE_BASE = 20261111
DESVIOS = [0.0, 0.5, 1.0, 1.5]
CONFIGURACOES = [
    ("Contagem/CRC/NRZ", "contagem", "crc", "nrz", "nenhuma"),
    ("Bytes/CRC/32-QAM", "bytes", "crc", "nrz", "32qam"),
    ("Entrelaçamento/Hamming/8PSK", "entrelacamento", "hamming", "manchester", "8psk"),
]


def executar():
    """Retorna uma linha de resultados para cada configuração e desvio."""
    resultados = []
    for indice_config, (nome, enquadramento, erro, banda, portadora) in enumerate(CONFIGURACOES):
        for indice_desvio, desvio in enumerate(DESVIOS):
            semente = SEMENTE_BASE + 100 * indice_config + indice_desvio
            random.seed(semente)
            config = dict(Simulador.CONFIG_PADRAO)
            config.update({
                "tamanho_quadro": 8,
                "enquadramento": enquadramento,
                "controle_erro": erro,
                "banda_base": banda,
                "portadora": portadora,
                "ruido_media": 0.0,
                "ruido_desvio": desvio,
            })
            tx = aceitos = corrigidos = detectados = texto_exato = 0
            for _ in range(REPETICOES):
                resultado = Simulador.simular(MENSAGEM, config)
                if "erro" in resultado:
                    raise RuntimeError(resultado["erro"])
                tx += len(resultado["tx_quadros_com_edc"])
                situacoes = resultado["rx_situacao_quadros"]
                aceitos += sum(s in ("ok", "corrigido") for s in situacoes)
                corrigidos += situacoes.count("corrigido")
                detectados += situacoes.count("erro_detectado")
                texto_exato += resultado["rx_texto"] == MENSAGEM
            sem_situacao = tx - aceitos - detectados
            resultados.append((nome, desvio, semente, tx, aceitos,
                               corrigidos, detectados, sem_situacao, texto_exato))
    return resultados


if __name__ == "__main__":
    print("Mensagem: {!r}; repeticoes por condicao: {}".format(MENSAGEM, REPETICOES))
    print("configuracao | desvio_V | semente | quadros_TX | aceitos | corrigidos | EDC_rejeitou | sem_situacao | textos_exatos")
    for linha in executar():
        print(" | ".join(str(valor) for valor in linha))
