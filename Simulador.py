"""
Simulador: rotina principal que liga todas as camadas.

    TRANSMISSOR (thread TX)                RECEPTOR (thread RX)
    Aplicação: texto -> bits               Aplicação: bits -> texto
    Enlace: quadros + EDC + enquadramento  Enlace: desenquadramento + EDC
    Física: banda-base ou portadora        Física: decodificação/demodulação
                 \\                            /
                  ---> Meio de comunicação --->
                       (sinal em Volts + ruído gaussiano)

O transmissor e o receptor rodam em threads separadas e só se
comunicam pela fila 'meio', que representa o meio de comunicação.

Para executar o programa:  python3 Simulador.py
"""

import queue
import threading

import CamadaAplicacao as aplicacao
import CamadaEnlace as enlace
import CamadaFisica as fisica

# Configuração inicial mostrada na interface.
CONFIG_PADRAO = {
    "tamanho_quadro": 8,            # bytes de dados por quadro (1 a 64)
    "enquadramento": "contagem",
    "controle_erro": "crc",
    "banda_base": "nrz",
    "portadora": "nenhuma",
    "ruido_media": 0.0,             # Volts
    "ruido_desvio": 0.0,            # Volts
}

# Opções de cada configuração: (valor usado no código, texto da interface).
OPCOES = {
    "enquadramento": [
        ("contagem", "Contagem de caracteres"),
        ("entrelacamento", "Entrelaçamento de bits"),
        ("bytes", "Flags + inserção de bytes"),
        ("bits", "Flags + inserção de bits"),
    ],
    "controle_erro": [
        ("paridade", "Bit de paridade par"),
        ("checksum", "Checksum"),
        ("crc", "CRC-32"),
        ("hamming", "Hamming (correção)"),
    ],
    "banda_base": [
        ("nrz", "NRZ-Polar"),
        ("manchester", "Manchester"),
        ("bipolar", "Bipolar"),
    ],
    "portadora": [
        ("nenhuma", "Nenhuma (envia banda-base)"),
        ("ask", "ASK"),
        ("fsk", "FSK"),
        ("8psk", "8PSK"),
        ("32qam", "32-QAM"),
    ],
}


def transmissor(texto, config, meio, resultado):
    """
    Lado TX: passa o texto pelas camadas de cima para baixo e coloca o
    sinal no meio de comunicação. Salva cada etapa em 'resultado'.
    """
    sinal_no_meio = None
    try:
        # Camada de aplicação
        bits = aplicacao.texto_para_bits(texto)
        resultado["tx_bits_aplicacao"] = bits

        # Camada de enlace
        quadros = enlace.dividir_em_quadros(bits, config["tamanho_quadro"])
        quadros_com_edc = []
        for quadro in quadros:
            quadros_com_edc.append(
                enlace.adicionar_controle_erro(quadro, config["controle_erro"]))
        resultado["tx_quadros_com_edc"] = quadros_com_edc
        bits_enquadrados = enlace.enquadrar(quadros_com_edc, config["enquadramento"])
        resultado["tx_bits_enquadrados"] = bits_enquadrados

        # Camada física: o sinal banda-base é sempre gerado (para o gráfico);
        # se uma portadora foi escolhida, é o sinal modulado que vai ao meio.
        sinal_banda_base = fisica.codificar_banda_base(bits_enquadrados, config["banda_base"])
        resultado["tx_sinal_banda_base"] = sinal_banda_base
        if config["portadora"] == "nenhuma":
            resultado["tx_sinal_portadora"] = None
            sinal_enviado = sinal_banda_base
        else:
            sinal_enviado = fisica.modular(bits_enquadrados, config["portadora"])
            resultado["tx_sinal_portadora"] = sinal_enviado

        # Meio de comunicação: o sinal ganha ruído no caminho até o RX.
        sinal_no_meio = fisica.meio_comunicacao(
            sinal_enviado, config["ruido_media"], config["ruido_desvio"])
    except Exception as erro:
        resultado["erro"] = "Transmissor: " + repr(erro)
    finally:
        # Sempre coloca algo na fila para o receptor não ficar esperando.
        meio.put(sinal_no_meio)


def receptor(config, meio, resultado):
    """
    Lado RX: retira o sinal do meio de comunicação e passa pelas
    camadas de baixo para cima. Salva cada etapa em 'resultado'.
    """
    sinal_recebido = meio.get()
    if sinal_recebido is None:
        return
    try:
        resultado["rx_sinal_recebido"] = sinal_recebido

        # Camada física
        if config["portadora"] == "nenhuma":
            bits = fisica.decodificar_banda_base(sinal_recebido, config["banda_base"])
        else:
            bits = fisica.demodular(sinal_recebido, config["portadora"])
        resultado["rx_bits_fisica"] = bits

        # Camada de enlace
        quadros = enlace.desenquadrar(bits, config["enquadramento"])
        bits_aplicacao = []
        situacoes = []
        for quadro in quadros:
            dados, situacao = enlace.verificar_controle_erro(
                quadro, config["controle_erro"], config["tamanho_quadro"])
            situacoes.append(situacao)
            if dados is not None:
                bits_aplicacao += dados
        resultado["rx_situacao_quadros"] = situacoes
        resultado["rx_bits_aplicacao"] = bits_aplicacao

        # Camada de aplicação
        resultado["rx_texto"] = aplicacao.bits_para_texto(bits_aplicacao)
    except Exception as erro:
        resultado["erro"] = "Receptor: " + repr(erro)


def simular(texto, config):
    """
    Executa uma transmissão completa do texto com a configuração dada.

    Retorna um dicionário com as saídas de cada camada:
        tx_bits_aplicacao, tx_quadros_com_edc, tx_bits_enquadrados,
        tx_sinal_banda_base, tx_sinal_portadora (None se não houver),
        rx_sinal_recebido, rx_bits_fisica, rx_situacao_quadros,
        rx_bits_aplicacao, rx_texto
    e a chave "erro" se alguma camada falhar.
    """
    meio = queue.Queue()
    resultado = {"tx_texto": texto}
    thread_tx = threading.Thread(target=transmissor, args=(texto, config, meio, resultado))
    thread_rx = threading.Thread(target=receptor, args=(config, meio, resultado))
    thread_rx.start()
    thread_tx.start()
    thread_tx.join()
    thread_rx.join()
    return resultado


if __name__ == "__main__":
    import InterfaceGUI
    InterfaceGUI.iniciar_interface(simular, CONFIG_PADRAO, OPCOES, enlace.tamanho_edc)
