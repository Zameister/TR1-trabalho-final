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
            limite = (len(dados) + enlace.quantidade_paridades_hamming(len(dados))
                      if tipo == "hamming" else len(com_edc))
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
    codigo = enlace.codificar_hamming_bloco([1, 1, 0, 1, 0, 0, 1, 0])
    assert codigo == bits_texto("011010110010")
    # erro no quinto bit, como no slide 45: a síndrome aponta a posição 5
    recebido = bits_texto("011000110010")
    assert enlace.decodificar_hamming_bloco(recebido, 8) == ([1, 1, 0, 1, 0, 0, 1, 0], "corrigido")


def teste_hamming_tamanhos_e_posicoes():
    """Cada tamanho usa um bloco; toda posição deve ser corrigível."""
    tamanhos_codificados = []
    for tamanho in range(1, 65):
        m = tamanho * 8
        r = enlace.quantidade_paridades_hamming(m)
        tamanhos_codificados.append((m + r + 7) // 8)
    assert len(set(tamanhos_codificados)) == 64  # RX identifica os bytes de dados sem cabeçalho novo

    for tamanho in [1, 2, 4, 8, 16, 32, 64]:
        dados = bits_aleatorios(tamanho)
        r = enlace.quantidade_paridades_hamming(tamanho * 8)
        assert (1 << r) >= tamanho * 8 + r + 1
        assert (1 << (r - 1)) < tamanho * 8 + r
        assert enlace.tamanho_edc("hamming", tamanho) == r
        codigo = enlace.adicionar_hamming(dados)
        assert len(codigo) == ((tamanho * 8 + r + 7) // 8) * 8
        assert enlace.verificar_hamming(codigo, tamanho) == (dados, "ok")
        for posicao in range(tamanho * 8 + r):
            recebido = codigo[:]
            recebido[posicao] ^= 1
            assert enlace.verificar_hamming(recebido, tamanho) == (dados, "corrigido"), (tamanho, posicao)
        if len(codigo) > tamanho * 8 + r:
            recebido = codigo[:]
            recebido[-1] ^= 1
            assert enlace.verificar_hamming(recebido, tamanho) == (None, "erro_detectado")
        if tamanho > 1:
            assert enlace.verificar_hamming(codigo, tamanho - 1) == (None, "erro_detectado")


def teste_hamming_enquadramentos_e_ultimo_quadro():
    """O tamanho do último quadro é inferido após cada desenquadramento."""
    for tamanho in [1, 2, 4, 8, 16, 32, 64]:
        for comprimento in [1, tamanho, tamanho + 1, 2 * tamanho - 1, 2 * tamanho + 3]:
            dados = bits_aleatorios(comprimento)
            quadros = enlace.dividir_em_quadros(dados, tamanho)
            codificados = [enlace.adicionar_controle_erro(quadro, "hamming") for quadro in quadros]
            for enquadramento in ENQUADRAMENTOS:
                fluxo = enlace.enquadrar(codificados, enquadramento)
                recebidos = enlace.desenquadrar(fluxo, enquadramento)
                assert recebidos == codificados, (tamanho, comprimento, enquadramento)
                recuperado = []
                for quadro in recebidos:
                    bloco, situacao = enlace.verificar_controle_erro(quadro, "hamming", tamanho)
                    assert situacao == "ok", (tamanho, comprimento, enquadramento)
                    recuperado += bloco
                assert recuperado == dados, (tamanho, comprimento, enquadramento)


def teste_hamming_mensagens_simulador():
    for enquadramento in ENQUADRAMENTOS:
        for tamanho in [1, 2, 4, 8, 16, 32]:
            for texto in ["A", "Olá!", "TR1: " + "x" * (tamanho + 1)]:
                config = dict(Simulador.CONFIG_PADRAO)
                config.update({"tamanho_quadro": tamanho, "enquadramento": enquadramento,
                               "controle_erro": "hamming"})
                resultado = Simulador.simular(texto, config)
                assert "erro" not in resultado, (enquadramento, tamanho, texto, resultado.get("erro"))
                assert resultado["rx_texto"] == texto, (enquadramento, tamanho, texto)
                assert all(situacao == "ok" for situacao in resultado["rx_situacao_quadros"])


def teste_hamming_todos_os_tamanhos():
    """Confere ida e volta também nos tamanhos intermediários, de 1 a 64 bytes."""
    for tamanho in range(1, 65):
        dados = bits_aleatorios(tamanho)
        r = enlace.quantidade_paridades_hamming(len(dados))
        assert (1 << r) >= len(dados) + r + 1
        assert r == 0 or (1 << (r - 1)) < len(dados) + r
        codificado = enlace.adicionar_hamming(dados)
        assert enlace.verificar_hamming(codificado, tamanho) == (dados, "ok")


def teste_hamming_limite_erros_multiplos():
    """Dois erros podem parecer um terceiro erro: não há garantia de correção."""
    dados = [0] * 8
    recebido = enlace.adicionar_hamming(dados)
    recebido[1] ^= 1  # posição 2
    recebido[2] ^= 1  # posição 3; síndrome 2 XOR 3 = 1
    recuperado, situacao = enlace.verificar_hamming(recebido, 1)
    assert situacao == "corrigido" and recuperado != dados

    recebido = enlace.adicionar_hamming(dados)
    recebido[3] ^= 1  # posição 4
    recebido[8] ^= 1  # posição 9; síndrome 4 XOR 9 = 13, fora do bloco
    assert enlace.verificar_hamming(recebido, 1) == (None, "erro_detectado")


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


def teste_integracao_cenarios_apresentacao():
    """Confere mensagens UTF-8, tamanhos, EDC, sinais e todos os protocolos."""
    tamanhos = [1, 2, 4, 8, 16, 32, 64]
    portadoras = ["nenhuma"] + PORTADORAS
    for tamanho in tamanhos:
        texto = "Olá, ação! ~} 🚀 " + "TR1-" * (tamanho // 4 + 3)
        dados = aplicacao.texto_para_bits(texto)
        for indice_enq, enquadramento in enumerate(ENQUADRAMENTOS):
            for indice_erro, controle in enumerate(CONTROLES_ERRO):
                config = dict(Simulador.CONFIG_PADRAO)
                config.update({"tamanho_quadro": tamanho, "enquadramento": enquadramento,
                               "controle_erro": controle,
                               "banda_base": BANDAS_BASE[(indice_enq + indice_erro) % 3],
                               "portadora": portadoras[(tamanho + indice_enq + indice_erro) % 5]})
                resultado = Simulador.simular(texto, config)
                caso = (tamanho, enquadramento, controle, config["portadora"])
                assert "erro" not in resultado, (caso, resultado.get("erro"))
                assert resultado["tx_bits_aplicacao"] == dados, caso
                assert resultado["rx_bits_aplicacao"] == dados, caso
                assert resultado["rx_texto"] == texto, caso
                quadros = enlace.dividir_em_quadros(dados, tamanho)
                codificados = resultado["tx_quadros_com_edc"]
                assert len(codificados) == len(quadros) == len(resultado["rx_situacao_quadros"]), caso
                assert all(s == "ok" for s in resultado["rx_situacao_quadros"]), caso
                for quadro, codificado in zip(quadros, codificados):
                    assert len(quadro) <= tamanho * 8 and len(quadro) % 8 == 0, caso
                    assert codificado == enlace.adicionar_controle_erro(quadro, controle), caso
                    if controle == "hamming":
                        r = enlace.quantidade_paridades_hamming(len(quadro))
                        assert len(codificado) == ((len(quadro) + r + 7) // 8) * 8, caso
                        assert r <= enlace.tamanho_edc("hamming", tamanho), caso
                fluxo = resultado["tx_bits_enquadrados"]
                assert resultado["tx_sinal_banda_base"] == fisica.codificar_banda_base(fluxo, config["banda_base"]), caso
                if config["portadora"] == "nenhuma":
                    assert resultado["tx_sinal_portadora"] is None, caso
                    assert resultado["rx_sinal_recebido"] == resultado["tx_sinal_banda_base"], caso
                else:
                    assert resultado["rx_sinal_recebido"] == resultado["tx_sinal_portadora"], caso
                confere_bits(resultado["rx_bits_fisica"], fluxo)


def teste_integracao_niveis_ruido():
    """Sem ruído há recuperação exata; com ruído, o simulador deve concluir."""
    estado = random.getstate()
    random.seed(2626)
    try:
        for enquadramento in ENQUADRAMENTOS:
            for desvio in [0.0, 0.2, 0.8, 2.0]:
                config = dict(Simulador.CONFIG_PADRAO)
                config.update({"enquadramento": enquadramento, "controle_erro": "hamming",
                               "portadora": "8psk", "ruido_desvio": desvio})
                resultado = Simulador.simular("Olá, mundo! ~}", config)
                assert "erro" not in resultado, (enquadramento, desvio, resultado.get("erro"))
                assert isinstance(resultado["rx_situacao_quadros"], list)
                assert isinstance(resultado["rx_texto"], str)
                if desvio == 0:
                    assert resultado["rx_texto"] == "Olá, mundo! ~}"
    finally:
        random.setstate(estado)


def teste_threads_e_fila():
    """Executa TX e RX em threads e confirma uma entrega pela fila."""
    import queue
    import threading

    class FilaContada(queue.Queue):
        def __init__(self):
            super().__init__()
            self.entregas = 0
            self.retiradas = 0

        def put(self, item, *args, **kwargs):
            self.entregas += 1
            return super().put(item, *args, **kwargs)

        def get(self, *args, **kwargs):
            item = super().get(*args, **kwargs)
            self.retiradas += 1
            return item

    config = dict(Simulador.CONFIG_PADRAO)
    config.update({"controle_erro": "hamming", "portadora": "32qam"})
    meio = FilaContada()
    resultado = {"tx_texto": "Fila: ação!"}
    rx = threading.Thread(target=Simulador.receptor, args=(config, meio, resultado), daemon=True)
    tx = threading.Thread(target=Simulador.transmissor,
                          args=("Fila: ação!", config, meio, resultado), daemon=True)
    rx.start()
    tx.start()
    tx.join(timeout=10)
    rx.join(timeout=10)
    assert not tx.is_alive() and not rx.is_alive()
    assert meio.entregas == meio.retiradas == 1 and meio.empty()
    assert "erro" not in resultado, resultado.get("erro")
    assert resultado["rx_texto"] == "Fila: ação!"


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


def teste_gui_edc_e_campos_hamming():
    """Confere o rótulo variável e os dados entregues aos painéis e gráficos."""
    gui = carregar_gui_para_teste()
    config = dict(Simulador.CONFIG_PADRAO)
    config.update({"tamanho_quadro": 2, "controle_erro": "hamming", "portadora": "8psk"})
    janela, _ = preparar_janela_teste(Simulador.simular, config)
    janela.combos["portadora"] = types_simples_combo("8PSK")
    janela.combos["controle_erro"] = type("ComboId", (), {"get_active_id": lambda self: config["controle_erro"]})()
    janela.spin_tamanho_quadro = type("Tamanho", (), {"get_value_as_int": lambda self: config["tamanho_quadro"]})()
    janela.rotulo_edc = CampoTeste()
    janela.tamanho_edc = enlace.tamanho_edc
    janela.atualizar_rotulo_edc()
    assert janela.rotulo_edc.texto == "Tamanho do EDC: até 5 bits"

    graficos = []
    janela.desenhar_grafico = lambda _e, _c, amostras, titulo, texto_vazio=None: graficos.append((amostras, titulo))
    janela.campo_mensagem.texto = "Olá ~}"
    janela.ao_clicar_enviar(None)
    resultado = Simulador.simular("Olá ~}", config)
    assert janela.buf_tx_quadros_edc.texto == gui.formatar_quadros(resultado["tx_quadros_com_edc"])
    assert janela.buf_tx_enquadrados.texto == gui.formatar_bits(resultado["tx_bits_enquadrados"])
    assert janela.buf_rx_bits_ap.texto == gui.formatar_bits(resultado["rx_bits_aplicacao"])
    assert janela.buf_rx_historico.texto == "RX: Olá ~}"
    assert janela.rotulo_contagem_quadros.texto == "Enlace — Quadros enviados: 4 | recebidos: 4"
    assert janela.buf_rx_situacao.texto == "\n".join(f"Quadro {i}: ok" for i in range(1, 5))
    assert graficos[0][0] == resultado["tx_sinal_banda_base"]
    assert graficos[1][0] == resultado["tx_sinal_portadora"]
    assert graficos[2][0] == resultado["rx_sinal_recebido"]
    assert graficos[1][1] == "TX — Portadora (8PSK)"

    config["controle_erro"] = "crc"
    janela.atualizar_rotulo_edc()
    assert janela.rotulo_edc.texto == "Tamanho do EDC: 32 bits"


def teste_gui_recorte_grafico():
    """Confere título, tensão e recorte de 800 amostras sem abrir GTK."""
    gui = carregar_gui_para_teste()
    janela = gui.JanelaSimulador.__new__(gui.JanelaSimulador)

    class Eixo:
        def __init__(self):
            self.chamadas = []
            self.transAxes = object()

        def __getattr__(self, nome):
            return lambda *args, **kwargs: self.chamadas.append((nome, args, kwargs))

    class Canvas:
        def __init__(self):
            self.desenhos = 0

        def draw(self):
            self.desenhos += 1

    eixo = Eixo()
    canvas = Canvas()
    amostras = list(range(1000))
    janela.desenhar_grafico(eixo, canvas, amostras, "Sinal RX")
    assert ("plot", (amostras[:800],), {"linewidth": 1.0}) in eixo.chamadas
    assert ("set_ylabel", ("Tensão (V)",), {"fontsize": 8}) in eixo.chamadas
    assert canvas.desenhos == 1
    janela.desenhar_grafico(eixo, canvas, None, "Sem portadora", "Sem portadora")
    assert any(nome == "text" and args[2] == "Sem portadora" for nome, args, _ in eixo.chamadas)
    assert canvas.desenhos == 2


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
    rodar("Hamming variável: tamanhos e posições", teste_hamming_tamanhos_e_posicoes)
    rodar("Hamming variável: enquadramentos e último quadro", teste_hamming_enquadramentos_e_ultimo_quadro)
    rodar("Hamming variável: mensagens no simulador", teste_hamming_mensagens_simulador)
    rodar("Hamming variável: todos os tamanhos", teste_hamming_todos_os_tamanhos)
    rodar("Hamming: limite com erros múltiplos", teste_hamming_limite_erros_multiplos)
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
    rodar("cenários de apresentação", teste_integracao_cenarios_apresentacao)
    rodar("níveis de ruído", teste_integracao_niveis_ruido)
    rodar("threads e fila", teste_threads_e_fila)

    print("\n== Interface (callbacks sem GTK) ==")
    rodar("mensagem vazia", teste_gui_mensagem_vazia)
    rodar("nenhum quadro aceito", teste_gui_nenhum_quadro_aceito)
    rodar("erro e nova transmissão", teste_gui_erro_e_nova_transmissao)
    rodar("título do gráfico RX", teste_gui_titulo_grafico_rx)
    rodar("EDC e campos do Hamming na interface", teste_gui_edc_e_campos_hamming)
    rodar("recorte do gráfico", teste_gui_recorte_grafico)

    print("\nResumo: {OK} ok, {FALHOU} falharam, {PENDENTE} pendentes".format(**resumo))
    if resumo["FALHOU"] or resumo["PENDENTE"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
