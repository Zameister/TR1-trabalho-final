"""
Testes do simulador. Executar com:  python3 testes.py

Cada teste mostra:
    [OK]        funcionou
    [FALHOU]    resultado diferente do esperado (mostra o motivo)
    [PENDENTE]  a função ainda não foi implementada
"""

import random

import CamadaAplicacao as aplicacao
import CamadaEnlace as enlace
import CamadaFisica as fisica
import Simulador

ENQUADRAMENTOS = ["contagem", "entrelacamento", "bytes", "bits"]
CONTROLES_ERRO = ["paridade", "checksum", "crc", "hamming"]
BANDAS_BASE = ["nrz", "manchester", "bipolar"]
PORTADORAS = ["ask", "fsk", "8psk", "32qam"]

resumo = {"OK": 0, "FALHOU": 0, "PENDENTE": 0}


def rodar(nome, teste):
    """Executa um teste e mostra o resultado."""
    try:
        teste()
        resumo["OK"] += 1
        print("[OK]       ", nome)
    except NotImplementedError:
        resumo["PENDENTE"] += 1
        print("[PENDENTE] ", nome)
    except Exception as erro:
        resumo["FALHOU"] += 1
        print("[FALHOU]   ", nome, "->", repr(erro))


def bits_aleatorios(quantidade_bytes):
    return [random.randint(0, 1) for _ in range(quantidade_bytes * 8)]


def byte(valor):
    return enlace.inteiro_para_bits(valor, 8)


# ---------------------------------------------------------------------
# Camada de aplicação
# ---------------------------------------------------------------------

def teste_aplicacao_letra():
    assert aplicacao.texto_para_bits("A") == [0, 1, 0, 0, 0, 0, 0, 1]


def teste_aplicacao_ida_e_volta():
    for texto in ["Olá, mundo!", "TR1 2026", "", "ç~^ 123"]:
        bits = aplicacao.texto_para_bits(texto)
        assert len(bits) % 8 == 0
        assert aplicacao.bits_para_texto(bits) == texto, texto


def teste_aplicacao_bits_sobrando():
    bits = aplicacao.texto_para_bits("oi") + [1, 0, 1]
    assert aplicacao.bits_para_texto(bits) == "oi"


# ---------------------------------------------------------------------
# Camada de enlace
# ---------------------------------------------------------------------

def teste_enquadramento_ida_e_volta(tipo):
    def teste():
        for quantidade in [1, 3, 5]:
            quadros = [bits_aleatorios(random.randint(1, 20)) for _ in range(quantidade)]
            fluxo = enlace.enquadrar(quadros, tipo)
            # até 7 bits de preenchimento podem chegar da camada física
            fluxo = fluxo + [0] * random.randint(0, 7)
            assert enlace.desenquadrar(fluxo, tipo) == quadros
    return teste


def teste_enquadramento_dados_especiais(tipo):
    """Quadros cheios de bytes iguais a FLAG, ESC e 0xFF."""
    def teste():
        quadros = [byte(0x7E) + byte(0x7D) + byte(0xFF), byte(0x7E) * 3, byte(0xFF) * 4]
        fluxo = enlace.enquadrar(quadros, tipo)
        assert enlace.desenquadrar(fluxo, tipo) == quadros
    return teste


def teste_enquadramento_lixo(tipo):
    """Fluxo aleatório (ruído forte) não pode gerar exceção."""
    def teste():
        for _ in range(50):
            enlace.desenquadrar(bits_aleatorios(random.randint(0, 40)), tipo)
    return teste


def teste_contagem_exemplo():
    # slide 28 da aula 08: o cabeçalho conta só os bytes de dados
    quadros = [byte(1) + byte(2) + byte(3), byte(4) + byte(6) + byte(7) + byte(8)]
    esperado = byte(3) + byte(1) + byte(2) + byte(3) + byte(4) + byte(4) + byte(6) + byte(7) + byte(8)
    assert enlace.enquadrar_contagem(quadros) == esperado


# Matriz do slide 24 da aula 09 (7 bits por linha, aqui com um 0 na
# frente para virar byte) e a linha de paridade das colunas.
LINHAS_SLIDE = ["1001110", "1100101", "1110100", "1110111",
                "1101111", "1110010", "1101011"]
PARIDADE_SLIDE = "1011110"


def bits_texto(texto):
    return [int(c) for c in texto]


def teste_entrelacamento_exemplo():
    dados = []
    for linha in LINHAS_SLIDE:
        dados += bits_texto("0" + linha)
    paridade = bits_texto("0" + PARIDADE_SLIDE)
    fluxo = enlace.enquadrar_entrelacamento([dados])
    assert fluxo == byte(8) + dados + paridade
    assert enlace.desenquadrar_entrelacamento(fluxo) == [dados]


def teste_entrelacamento_rajada():
    """Rajada de 6 bits (como no slide): o quadro tem que ser descartado."""
    dados = []
    for linha in LINHAS_SLIDE:
        dados += bits_texto("0" + linha)
    fluxo = enlace.enquadrar_entrelacamento([dados])
    for posicao in range(8 + 13, 8 + 19):    # 6 bits seguidos da 2a/3a linha
        fluxo[posicao] ^= 1
    assert enlace.desenquadrar_entrelacamento(fluxo) == []


def teste_entrelacamento_antes_do_hamming():
    dados = byte(0x41)
    com_hamming = enlace.adicionar_hamming(dados)
    alterado = com_hamming[:]
    alterado[2] ^= 1
    assert enlace.verificar_hamming(alterado) == (dados, "corrigido")
    fluxo = enlace.enquadrar_entrelacamento([com_hamming])
    fluxo[8 + 2] ^= 1  # mesmo erro, agora dentro do quadro entrelaçado
    assert enlace.desenquadrar_entrelacamento(fluxo) == []


def teste_insercao_bytes_exemplo():
    quadros = [byte(0x41) + byte(0x7E)]
    esperado = byte(0x7E) + byte(0x41) + byte(0x7D) + byte(0x7E) + byte(0x7E)
    assert enlace.enquadrar_insercao_bytes(quadros) == esperado


def teste_insercao_bits_exemplo():
    quadros = [[1, 1, 1, 1, 1, 1, 1, 1]]
    flag = [0, 1, 1, 1, 1, 1, 1, 0]
    esperado = flag + [1, 1, 1, 1, 1, 0, 1, 1, 1] + flag
    assert enlace.enquadrar_insercao_bits(quadros) == esperado


def teste_controle_ida_e_volta(tipo):
    def teste():
        for tamanho in [1, 2, 7, 16]:
            dados = bits_aleatorios(tamanho)
            com_edc = enlace.adicionar_controle_erro(dados, tipo)
            assert len(com_edc) % 8 == 0, "quadro com EDC deve ser múltiplo de 8"
            assert enlace.verificar_controle_erro(com_edc, tipo) == (dados, "ok")
    return teste


def teste_controle_detecta_1_bit(tipo):
    """Inverte 1 bit: detecção deve descartar, Hamming deve corrigir."""
    def teste():
        for _ in range(30):
            dados = bits_aleatorios(4)
            com_edc = enlace.adicionar_controle_erro(dados, tipo)
            # no Hamming os bits de preenchimento do final não são protegidos
            limite = (len(com_edc) // 12) * 12 if tipo == "hamming" else len(com_edc)
            posicao = random.randrange(limite)
            com_edc[posicao] ^= 1
            resultado = enlace.verificar_controle_erro(com_edc, tipo)
            if tipo == "hamming":
                assert resultado == (dados, "corrigido")
            else:
                assert resultado == (None, "erro_detectado")
    return teste


def teste_controle_lixo(tipo):
    def teste():
        for _ in range(50):
            enlace.verificar_controle_erro(bits_aleatorios(random.randint(0, 10)), tipo)
    return teste


def teste_checksum_exemplo():
    # slide 26 da aula 09: 10101001 + 00111001 = 11100010 -> 00011101
    dados = bits_texto("10101001") + bits_texto("00111001")
    assert enlace.calcular_checksum(dados) == 0b00011101
    # slide 27: no receptor a soma de tudo complementada dá zero
    recebido = dados + bits_texto("00011101")
    assert enlace.verificar_checksum(recebido) == (dados, "ok")


def teste_crc_exemplo():
    # dados com um único bit 1 seguido de 32 zeros: o resto é o próprio
    # polinômio sem o bit mais alto
    assert enlace.calcular_crc32([1]) == enlace.inteiro_para_bits(0x04C11DB7, 32)


def teste_crc_sem_dados():
    assert enlace.verificar_crc32([0] * 32) == (None, "erro_detectado")
    dados = byte(0x41)
    assert enlace.verificar_crc32(enlace.adicionar_crc32(dados)) == (dados, "ok")


def teste_hamming_exemplo():
    # Exemplo 1 dos slides (aula 09): dados 1 101 001 nas posições 3,5..7,9..11
    # dão P1=0, P2=1, P4=0, P8=1 -> 01101011001. Com 8 bits, o 8º bit de
    # dados (posição 12) é 0 e não muda nenhuma paridade.
    codigo = enlace.codificar_hamming_byte([1, 1, 0, 1, 0, 0, 1, 0])
    assert codigo == bits_texto("011010110010")
    # erro no quinto bit, como no slide 45: a síndrome aponta a posição 5
    recebido = bits_texto("011000110010")
    assert enlace.decodificar_hamming_bloco(recebido) == ([1, 1, 0, 1, 0, 0, 1, 0], "corrigido")


# ---------------------------------------------------------------------
# Camada física
# ---------------------------------------------------------------------

def confere_bits(recebidos, enviados):
    """Os bits enviados devem voltar; pode haver até 4 zeros a mais."""
    assert recebidos[:len(enviados)] == enviados, "bits diferentes"
    extra = recebidos[len(enviados):]
    assert len(extra) <= 4 and all(b == 0 for b in extra), "preenchimento errado"


def teste_banda_base_ida_e_volta(tipo):
    def teste():
        bits = [random.randint(0, 1) for _ in range(53)]
        sinal = fisica.codificar_banda_base(bits, tipo)
        assert len(sinal) == len(bits) * fisica.AMOSTRAS_POR_BIT
        assert fisica.decodificar_banda_base(sinal, tipo) == bits
        com_ruido = fisica.meio_comunicacao(sinal, 0.0, 0.3)
        assert fisica.decodificar_banda_base(com_ruido, tipo) == bits
    return teste


def teste_portadora_ida_e_volta(tipo):
    def teste():
        for quantidade in [1, 7, 53, 64]:
            bits = [random.randint(0, 1) for _ in range(quantidade)]
            sinal = fisica.modular(bits, tipo)
            assert len(sinal) % fisica.AMOSTRAS_POR_SIMBOLO == 0
            confere_bits(fisica.demodular(sinal, tipo), bits)
            com_ruido = fisica.meio_comunicacao(sinal, 0.0, 0.05)
            confere_bits(fisica.demodular(com_ruido, tipo), bits)
    return teste


def teste_banda_base_exemplos():
    n = fisica.AMOSTRAS_POR_BIT
    v = fisica.TENSAO
    assert fisica.codificar_nrz_polar([1, 0]) == [v] * n + [-v] * n
    assert fisica.codificar_manchester([1]) == [v] * (n // 2) + [-v] * (n // 2)
    assert fisica.codificar_bipolar([1, 0, 1]) == [v] * n + [0.0] * n + [-v] * n


def teste_meio_sem_ruido():
    sinal = [1.0, -1.0, 0.5]
    assert fisica.meio_comunicacao(sinal, 0.0, 0.0) == sinal


def teste_meio_media_ruido():
    recebido = fisica.meio_comunicacao([0.0] * 20000, 0.5, 0.2)
    assert abs(sum(recebido) / len(recebido) - 0.5) < 0.02


# ---------------------------------------------------------------------
# Integração (todas as combinações, sem ruído)
# ---------------------------------------------------------------------

def teste_integracao_completa():
    texto = "Olá! Teste do simulador de TR1 ~^~ 0123456789"
    for enquadramento in ENQUADRAMENTOS:
        for controle in CONTROLES_ERRO:
            for banda in BANDAS_BASE:
                for portadora in ["nenhuma"] + PORTADORAS:
                    config = dict(Simulador.CONFIG_PADRAO)
                    config.update({
                        "tamanho_quadro": random.randint(1, 16),
                        "enquadramento": enquadramento,
                        "controle_erro": controle,
                        "banda_base": banda,
                        "portadora": portadora,
                    })
                    resultado = Simulador.simular(texto, config)
                    combinacao = (enquadramento, controle, banda, portadora)
                    if "erro" in resultado:
                        if "NotImplementedError" in resultado["erro"]:
                            raise NotImplementedError
                        raise AssertionError(str(combinacao) + " " + resultado["erro"])
                    assert resultado["rx_texto"] == texto, combinacao
                    assert all(s == "ok" for s in resultado["rx_situacao_quadros"]), combinacao


def teste_integracao_com_ruido_forte():
    """Com muito ruído o texto pode chegar errado, mas nada pode travar."""
    for portadora in ["nenhuma"] + PORTADORAS:
        config = dict(Simulador.CONFIG_PADRAO)
        config.update({"portadora": portadora, "ruido_desvio": 2.0, "ruido_media": 0.3})
        for enquadramento in ENQUADRAMENTOS:
            config["enquadramento"] = enquadramento
            resultado = Simulador.simular("ruído forte", config)
            if "erro" in resultado:
                if "NotImplementedError" in resultado["erro"]:
                    raise NotImplementedError
                raise AssertionError(resultado["erro"])


# ---------------------------------------------------------------------
# Interface: exercita os callbacks sem abrir uma janela GTK
# ---------------------------------------------------------------------

def carregar_gui_para_teste():
    """Carrega os callbacks com substitutos mínimos para as bibliotecas gráficas."""
    import importlib.util
    import sys
    import types
    from pathlib import Path

    gi = types.ModuleType("gi")
    gi.require_version = lambda *_args: None
    repository = types.ModuleType("gi.repository")
    repository.Gtk = types.SimpleNamespace(Window=object)
    gi.repository = repository

    matplotlib = types.ModuleType("matplotlib")
    figure = types.ModuleType("matplotlib.figure")
    figure.Figure = object
    backends = types.ModuleType("matplotlib.backends")
    backend_gtk = types.ModuleType("matplotlib.backends.backend_gtk3agg")
    backend_gtk.FigureCanvasGTK3Agg = object
    matplotlib.figure = figure
    matplotlib.backends = backends
    backends.backend_gtk3agg = backend_gtk

    substitutos = {
        "gi": gi, "gi.repository": repository,
        "matplotlib": matplotlib, "matplotlib.figure": figure,
        "matplotlib.backends": backends,
        "matplotlib.backends.backend_gtk3agg": backend_gtk,
    }
    anteriores = {nome: sys.modules.get(nome) for nome in substitutos}
    try:
        sys.modules.update(substitutos)
        caminho = Path(__file__).with_name("InterfaceGUI.py")
        spec = importlib.util.spec_from_file_location("interface_gui_teste", caminho)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo
    finally:
        for nome, anterior in anteriores.items():
            if anterior is None:
                sys.modules.pop(nome, None)
            else:
                sys.modules[nome] = anterior


class CampoTeste:
    def __init__(self, texto=""):
        self.texto = texto

    def get_text(self):
        return self.texto

    def set_text(self, texto):
        self.texto = texto

    def get_end_iter(self):
        return None

    def get_char_count(self):
        return len(self.texto)

    def insert(self, _posicao, texto):
        self.texto += texto


def preparar_janela_teste(simular, config):
    gui = carregar_gui_para_teste()
    janela = gui.JanelaSimulador.__new__(gui.JanelaSimulador)
    janela.campo_mensagem = CampoTeste()
    janela.rotulo_status = CampoTeste()
    janela.simular = simular
    janela.ler_configuracao = lambda: config
    janela.tem_resultado_anterior = False
    janela.combos = {
        "banda_base": types_simples_combo("NRZ-Polar"),
        "portadora": types_simples_combo("Nenhuma"),
    }
    for nome in ["buf_tx_bits_ap", "buf_tx_quadros_edc", "buf_tx_enquadrados",
                 "buf_rx_historico", "buf_rx_situacao", "buf_rx_bits_fis",
                 "buf_rx_bits_ap", "rotulo_contagem_quadros"]:
        setattr(janela, nome, CampoTeste())
    for nome in ["ax_tx_bb", "canvas_tx_bb", "ax_tx_port", "canvas_tx_port",
                 "ax_rx_sinal", "canvas_rx_sinal"]:
        setattr(janela, nome, object())
    titulos = []
    janela.desenhar_grafico = lambda _eixo, _canvas, _amostras, titulo, texto_vazio=None: titulos.append(titulo)
    return janela, titulos


def types_simples_combo(texto):
    class Combo:
        def get_active_text(self):
            return texto
    return Combo()


def teste_gui_mensagem_vazia():
    chamadas = []
    janela, _ = preparar_janela_teste(lambda texto, _config: chamadas.append(texto),
                                     dict(Simulador.CONFIG_PADRAO))
    janela.campo_mensagem.texto = "  "
    janela.ao_clicar_enviar(None)
    assert chamadas == []
    assert "Digite uma mensagem" in janela.rotulo_status.texto
    assert janela.buf_rx_historico.texto == ""


def teste_gui_nenhum_quadro_aceito():
    for situacoes in [[], ["erro_detectado"]]:
        resultado = {"tx_quadros_com_edc": [[1] * 8],
                     "rx_situacao_quadros": situacoes,
                     "rx_bits_aplicacao": [], "rx_texto": ""}
        janela, _ = preparar_janela_teste(lambda _texto, _config: resultado,
                                         dict(Simulador.CONFIG_PADRAO))
        janela.campo_mensagem.texto = "A"
        janela.ao_clicar_enviar(None)
        assert janela.buf_rx_historico.texto == "RX: Nenhum quadro aceito"
        assert "Nenhum quadro aceito" in janela.rotulo_status.texto


def teste_gui_erro_e_nova_transmissao():
    config = dict(Simulador.CONFIG_PADRAO)
    chamadas = []

    def simular(texto, configuracao):
        chamadas.append(texto)
        if texto == "falha":
            return {"erro": "falha de teste"}
        return Simulador.simular(texto, configuracao)

    janela, _ = preparar_janela_teste(simular, config)
    for texto in ["A", "falha", "B"]:
        janela.campo_mensagem.texto = texto
        janela.ao_clicar_enviar(None)
        if texto == "falha":
            assert "transmissão anterior" in janela.rotulo_status.texto
            assert janela.buf_rx_historico.texto == "RX: A"
    assert chamadas == ["A", "falha", "B"]
    assert janela.buf_rx_historico.texto == "RX: A\nRX: B"
    assert janela.rotulo_status.texto == "Mensagem recebida corretamente."


def teste_gui_titulo_grafico_rx():
    config = dict(Simulador.CONFIG_PADRAO)
    janela, titulos = preparar_janela_teste(Simulador.simular, config)
    janela.campo_mensagem.texto = "A"
    janela.ao_clicar_enviar(None)
    assert titulos[-1] == "RX — Sinal recebido (sem ruído)"
    config["ruido_desvio"] = 0.5
    janela.ao_clicar_enviar(None)
    assert titulos[-1] == "RX — Sinal recebido (com ruído)"


def main():
    random.seed(2026)
    print("== Camada de aplicação ==")
    rodar("letra A", teste_aplicacao_letra)
    rodar("texto -> bits -> texto", teste_aplicacao_ida_e_volta)
    rodar("ignora bits sobrando", teste_aplicacao_bits_sobrando)

    print("\n== Camada de enlace: enquadramento ==")
    rodar("exemplo contagem", teste_contagem_exemplo)
    rodar("exemplo entrelaçamento (slide)", teste_entrelacamento_exemplo)
    rodar("entrelaçamento detecta rajada", teste_entrelacamento_rajada)
    rodar("entrelaçamento descarta antes do Hamming", teste_entrelacamento_antes_do_hamming)
    rodar("exemplo inserção de bytes", teste_insercao_bytes_exemplo)
    rodar("exemplo inserção de bits", teste_insercao_bits_exemplo)
    for tipo in ENQUADRAMENTOS:
        rodar("ida e volta " + tipo, teste_enquadramento_ida_e_volta(tipo))
        rodar("dados especiais " + tipo, teste_enquadramento_dados_especiais(tipo))
        rodar("fluxo corrompido " + tipo, teste_enquadramento_lixo(tipo))

    print("\n== Camada de enlace: controle de erro ==")
    rodar("exemplo checksum", teste_checksum_exemplo)
    rodar("exemplo CRC-32", teste_crc_exemplo)
    rodar("CRC-32 sem dados", teste_crc_sem_dados)
    rodar("exemplo Hamming", teste_hamming_exemplo)
    for tipo in CONTROLES_ERRO:
        rodar("ida e volta " + tipo, teste_controle_ida_e_volta(tipo))
        rodar("erro de 1 bit " + tipo, teste_controle_detecta_1_bit(tipo))
        rodar("quadro corrompido " + tipo, teste_controle_lixo(tipo))

    print("\n== Camada física e meio ==")
    rodar("exemplos banda-base", teste_banda_base_exemplos)
    for tipo in BANDAS_BASE:
        rodar("banda-base " + tipo, teste_banda_base_ida_e_volta(tipo))
    for tipo in PORTADORAS:
        rodar("portadora " + tipo, teste_portadora_ida_e_volta(tipo))
    rodar("meio sem ruído", teste_meio_sem_ruido)
    rodar("meio com média de ruído", teste_meio_media_ruido)

    print("\n== Integração ==")
    rodar("todas as combinações sem ruído", teste_integracao_completa)
    rodar("ruído forte não trava", teste_integracao_com_ruido_forte)

    print("\n== Interface (callbacks sem GTK) ==")
    rodar("mensagem vazia", teste_gui_mensagem_vazia)
    rodar("nenhum quadro aceito", teste_gui_nenhum_quadro_aceito)
    rodar("erro e nova transmissão", teste_gui_erro_e_nova_transmissao)
    rodar("título do gráfico RX", teste_gui_titulo_grafico_rx)

    print("\nResumo: {OK} ok, {FALHOU} falharam, {PENDENTE} pendentes".format(**resumo))


if __name__ == "__main__":
    main()
