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
    quadros = [byte(0x41) + byte(0x42)]
    assert enlace.enquadrar_contagem(quadros) == byte(3) + byte(0x41) + byte(0x42)


def teste_entrelacamento_exemplo():
    a = [1, 1, 1, 1, 1, 1, 1, 1]
    b = [0, 0, 0, 0, 0, 0, 0, 0]
    assert enlace.entrelacar_bits(a + b) == [1, 0] * 8
    assert enlace.desentrelacar_bits([1, 0] * 8) == a + b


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
    # 0x0001 + 0xF203 = 0xF204 -> complemento = 0x0DFB
    dados = byte(0x00) + byte(0x01) + byte(0xF2) + byte(0x03)
    assert enlace.calcular_checksum(dados) == 0x0DFB


def teste_crc_exemplo():
    # dados com um único bit 1 seguido de 32 zeros: o resto é o próprio
    # polinômio sem o bit mais alto
    assert enlace.calcular_crc32([1]) == enlace.inteiro_para_bits(0x04C11DB7, 32)


def teste_hamming_exemplo():
    # dados 1011 0000 -> posições 3,5,6,7 = 1,0,1,1
    codigo = enlace.codificar_hamming_byte([1, 0, 1, 1, 0, 0, 0, 0])
    assert codigo == [0, 1, 1, 0, 0, 1, 1, 0, 0, 0, 0, 0]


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


def main():
    random.seed(2026)
    print("== Camada de aplicação ==")
    rodar("letra A", teste_aplicacao_letra)
    rodar("texto -> bits -> texto", teste_aplicacao_ida_e_volta)
    rodar("ignora bits sobrando", teste_aplicacao_bits_sobrando)

    print("\n== Camada de enlace: enquadramento ==")
    rodar("exemplo contagem", teste_contagem_exemplo)
    rodar("exemplo entrelaçamento", teste_entrelacamento_exemplo)
    rodar("exemplo inserção de bytes", teste_insercao_bytes_exemplo)
    rodar("exemplo inserção de bits", teste_insercao_bits_exemplo)
    for tipo in ENQUADRAMENTOS:
        rodar("ida e volta " + tipo, teste_enquadramento_ida_e_volta(tipo))
        rodar("dados especiais " + tipo, teste_enquadramento_dados_especiais(tipo))
        rodar("fluxo corrompido " + tipo, teste_enquadramento_lixo(tipo))

    print("\n== Camada de enlace: controle de erro ==")
    rodar("exemplo checksum", teste_checksum_exemplo)
    rodar("exemplo CRC-32", teste_crc_exemplo)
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

    print("\nResumo: {OK} ok, {FALHOU} falharam, {PENDENTE} pendentes".format(**resumo))


if __name__ == "__main__":
    main()
