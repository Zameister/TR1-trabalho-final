"""
Camada Física e Meio de Comunicação.

Transmissor:
    bits -> codificação banda-base (NRZ-Polar, Manchester ou Bipolar)
    bits -> modulação por portadora (ASK, FSK, 8PSK ou 32-QAM)

Meio de comunicação:
    sinal (Volts) + ruído gaussiano n(média, desvio padrão)

Receptor:
    sinal -> decodificação banda-base ou demodulação -> bits

Convenções do projeto:
    - bits são sempre uma lista de inteiros 0 ou 1;
    - um sinal é sempre uma lista de floats em Volts (uma amostra por
      posição da lista);
    - banda-base: cada bit vira AMOSTRAS_POR_BIT amostras;
    - portadora: cada símbolo vira AMOSTRAS_POR_SIMBOLO amostras e a
      portadora completa um número inteiro de ciclos por símbolo;
    - os moduladores tratam os bits como NRZ: o bit 1 e o bit 0 são
      levados à portadora como dois níveis diferentes (amplitude,
      frequência ou fase);
    - 8PSK (3 bits/símbolo) e 32-QAM (5 bits/símbolo) completam os bits
      com zeros no final. O demodulador devolve esses zeros também
      (no máximo 4 bits a mais), e a camada de enlace os ignora.
"""

import math
import random

# Tensão de pico do sinal, em Volts.
TENSAO = 1.0

# Amostras usadas para representar 1 bit na banda-base (número par,
# para o Manchester dividir o bit em duas metades iguais).
AMOSTRAS_POR_BIT = 20

# Amostras usadas para representar 1 símbolo modulado.
AMOSTRAS_POR_SIMBOLO = 40

# Ciclos completos da portadora dentro de um símbolo.
CICLOS_PORTADORA = 2

# Frequências do FSK (ciclos por símbolo) para o bit 0 e o bit 1.
CICLOS_FSK_BIT_0 = 2
CICLOS_FSK_BIT_1 = 4

# 8PSK: grupos de 3 bits na ordem das fases 0°, 45°, 90°, ..., 315°.
# Código Gray: fases vizinhas diferem em apenas 1 bit.
TABELA_8PSK = [
    [0, 0, 0], [0, 0, 1], [0, 1, 1], [0, 1, 0],
    [1, 1, 0], [1, 1, 1], [1, 0, 1], [1, 0, 0],
]


def criar_constelacao_32qam():
    """
    Constelação 32-QAM em cruz: pontos (I, Q) com I e Q em
    {-5, -3, -1, 1, 3, 5}, sem os 4 cantos (|I| = 5 e |Q| = 5).
    O índice do ponto na lista, escrito em 5 bits, é o símbolo.
    """
    niveis = [-5, -3, -1, 1, 3, 5]
    pontos = []
    for q in niveis:
        for i in niveis:
            if abs(i) == 5 and abs(q) == 5:
                continue
            pontos.append((i, q))
    return pontos


CONSTELACAO_32QAM = criar_constelacao_32qam()


# ---------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------

def media(valores):
    """Média aritmética de uma lista de números."""
    return sum(valores) / len(valores)


def dividir_em_janelas(sinal, tamanho):
    """Divide o sinal em pedaços de 'tamanho' amostras (ignora sobra)."""
    janelas = []
    for inicio in range(0, len(sinal) - tamanho + 1, tamanho):
        janelas.append(sinal[inicio:inicio + tamanho])
    return janelas


def completar_bits(bits, bits_por_simbolo):
    """Completa com zeros até um múltiplo de bits_por_simbolo."""
    sobra = len(bits) % bits_por_simbolo
    if sobra == 0:
        return list(bits)
    return list(bits) + [0] * (bits_por_simbolo - sobra)


def gerar_portadora(amplitude, ciclos, fase):
    """
    Gera um símbolo: amplitude * cos(2*pi*ciclos*n/N + fase),
    com n = 0 .. N-1 e N = AMOSTRAS_POR_SIMBOLO.
    """
    simbolo = []
    for n in range(AMOSTRAS_POR_SIMBOLO):
        angulo = 2 * math.pi * ciclos * n / AMOSTRAS_POR_SIMBOLO + fase
        simbolo.append(amplitude * math.cos(angulo))
    return simbolo


def correlacionar(janela, ciclos):
    """
    Projeta um símbolo recebido em cos e sin da portadora.
    Retorna (I, Q) tais que o símbolo A*cos(wt + fase) dá
    I = A*cos(fase) e Q = A*sin(fase).
    """
    total_i = 0.0
    total_q = 0.0
    for n, amostra in enumerate(janela):
        angulo = 2 * math.pi * ciclos * n / AMOSTRAS_POR_SIMBOLO
        total_i += amostra * math.cos(angulo)
        total_q -= amostra * math.sin(angulo)
    fator = 2 / AMOSTRAS_POR_SIMBOLO
    return total_i * fator, total_q * fator


# ---------------------------------------------------------------------
# Modulação digital (banda-base)
# ---------------------------------------------------------------------

def codificar_nrz_polar(bits):
    """Bit 1 -> +TENSAO; bit 0 -> -TENSAO, durante o bit inteiro."""
    sinal = []
    for bit in bits:
        nivel = TENSAO if bit == 1 else -TENSAO
        sinal += [nivel] * AMOSTRAS_POR_BIT
    return sinal


def decodificar_nrz_polar(sinal):
    """Média do bit maior que 0 V -> 1; senão -> 0."""
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_BIT):
        bits.append(1 if media(janela) > 0 else 0)
    return bits


def codificar_manchester(bits):
    """
    Manchester (XOR do NRZ com o clock):
    bit 1 -> +TENSAO na primeira metade e -TENSAO na segunda;
    bit 0 -> -TENSAO na primeira metade e +TENSAO na segunda.
    """
    metade = AMOSTRAS_POR_BIT // 2
    sinal = []
    for bit in bits:
        if bit == 1:
            sinal += [TENSAO] * metade + [-TENSAO] * metade
        else:
            sinal += [-TENSAO] * metade + [TENSAO] * metade
    return sinal


def decodificar_manchester(sinal):
    """Primeira metade maior que a segunda -> 1; senão -> 0."""
    metade = AMOSTRAS_POR_BIT // 2
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_BIT):
        primeira = media(janela[:metade])
        segunda = media(janela[metade:])
        bits.append(1 if primeira > segunda else 0)
    return bits


def codificar_bipolar(bits):
    """
    Bipolar (AMI): bit 0 -> 0 V; bit 1 -> alterna entre +TENSAO e
    -TENSAO, começando por +TENSAO.
    """
    sinal = []
    proximo_nivel = TENSAO
    for bit in bits:
        if bit == 1:
            sinal += [proximo_nivel] * AMOSTRAS_POR_BIT
            proximo_nivel = -proximo_nivel
        else:
            sinal += [0.0] * AMOSTRAS_POR_BIT
    return sinal


def decodificar_bipolar(sinal):
    """|média do bit| maior que TENSAO/2 -> 1; senão -> 0."""
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_BIT):
        bits.append(1 if abs(media(janela)) > TENSAO / 2 else 0)
    return bits


# ---------------------------------------------------------------------
# Modulação por portadora
# ---------------------------------------------------------------------

def modular_ask(bits):
    """ASK (liga-desliga): bit 1 -> portadora com TENSAO; bit 0 -> 0 V."""
    sinal = []
    for bit in bits:
        amplitude = TENSAO if bit == 1 else 0.0
        sinal += gerar_portadora(amplitude, CICLOS_PORTADORA, 0.0)
    return sinal


def demodular_ask(sinal):
    """Amplitude medida (correlação) maior que TENSAO/2 -> 1."""
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_SIMBOLO):
        i, q = correlacionar(janela, CICLOS_PORTADORA)
        amplitude = math.sqrt(i * i + q * q)
        bits.append(1 if amplitude > TENSAO / 2 else 0)
    return bits


def modular_fsk(bits):
    """FSK: bit 0 -> CICLOS_FSK_BIT_0; bit 1 -> CICLOS_FSK_BIT_1."""
    sinal = []
    for bit in bits:
        ciclos = CICLOS_FSK_BIT_1 if bit == 1 else CICLOS_FSK_BIT_0
        sinal += gerar_portadora(TENSAO, ciclos, 0.0)
    return sinal


def demodular_fsk(sinal):
    """Mede a energia nas duas frequências e escolhe a maior."""
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_SIMBOLO):
        i0, q0 = correlacionar(janela, CICLOS_FSK_BIT_0)
        i1, q1 = correlacionar(janela, CICLOS_FSK_BIT_1)
        energia_0 = i0 * i0 + q0 * q0
        energia_1 = i1 * i1 + q1 * q1
        bits.append(1 if energia_1 > energia_0 else 0)
    return bits


def modular_8psk(bits):
    """8PSK: cada 3 bits escolhem uma das 8 fases (índice * 45°)."""
    bits = completar_bits(bits, 3)
    sinal = []
    for inicio in range(0, len(bits), 3):
        indice = TABELA_8PSK.index(bits[inicio:inicio + 3])
        fase = indice * 2 * math.pi / 8
        sinal += gerar_portadora(TENSAO, CICLOS_PORTADORA, fase)
    return sinal


def demodular_8psk(sinal):
    """Mede a fase de cada símbolo e escolhe a fase mais próxima."""
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_SIMBOLO):
        i, q = correlacionar(janela, CICLOS_PORTADORA)
        fase = math.atan2(q, i)
        indice = round(fase / (2 * math.pi / 8)) % 8
        bits += TABELA_8PSK[indice]
    return bits


def modular_32qam(bits):
    """
    32-QAM: cada 5 bits escolhem um ponto (I, Q) da constelação.
    Símbolo = (TENSAO/5) * (I*cos(wt) - Q*sin(wt)), escrito como uma
    portadora com amplitude e fase do ponto.
    """
    bits = completar_bits(bits, 5)
    sinal = []
    for inicio in range(0, len(bits), 5):
        indice = int("".join(str(b) for b in bits[inicio:inicio + 5]), 2)
        i, q = CONSTELACAO_32QAM[indice]
        amplitude = (TENSAO / 5) * math.sqrt(i * i + q * q)
        fase = math.atan2(q, i)
        sinal += gerar_portadora(amplitude, CICLOS_PORTADORA, fase)
    return sinal


def demodular_32qam(sinal):
    """Mede (I, Q) de cada símbolo e escolhe o ponto mais próximo."""
    bits = []
    for janela in dividir_em_janelas(sinal, AMOSTRAS_POR_SIMBOLO):
        i, q = correlacionar(janela, CICLOS_PORTADORA)
        i = i * 5 / TENSAO
        q = q * 5 / TENSAO
        melhor_indice = 0
        menor_distancia = None
        for indice, (pi, pq) in enumerate(CONSTELACAO_32QAM):
            distancia = (i - pi) ** 2 + (q - pq) ** 2
            if menor_distancia is None or distancia < menor_distancia:
                menor_distancia = distancia
                melhor_indice = indice
        bits += [int(b) for b in format(melhor_indice, "05b")]
    return bits


# ---------------------------------------------------------------------
# Meio de comunicação
# ---------------------------------------------------------------------

def meio_comunicacao(sinal, media_ruido, desvio_ruido):
    """
    Soma a cada amostra (em Volts) um ruído gaussiano
    n(media_ruido, desvio_ruido). Com desvio 0 e média 0 o sinal
    passa sem alteração.
    """
    recebido = []
    for amostra in sinal:
        recebido.append(amostra + random.gauss(media_ruido, desvio_ruido))
    return recebido


# ---------------------------------------------------------------------
# Funções chamadas pelo Simulador (escolhem o protocolo pelo nome)
# ---------------------------------------------------------------------

def codificar_banda_base(bits, tipo):
    """tipo: "nrz", "manchester" ou "bipolar"."""
    if tipo == "nrz":
        return codificar_nrz_polar(bits)
    if tipo == "manchester":
        return codificar_manchester(bits)
    if tipo == "bipolar":
        return codificar_bipolar(bits)
    raise ValueError("Codificação banda-base desconhecida: " + tipo)


def decodificar_banda_base(sinal, tipo):
    """Operação inversa de codificar_banda_base."""
    if tipo == "nrz":
        return decodificar_nrz_polar(sinal)
    if tipo == "manchester":
        return decodificar_manchester(sinal)
    if tipo == "bipolar":
        return decodificar_bipolar(sinal)
    raise ValueError("Codificação banda-base desconhecida: " + tipo)


def modular(bits, tipo):
    """tipo: "ask", "fsk", "8psk" ou "32qam"."""
    if tipo == "ask":
        return modular_ask(bits)
    if tipo == "fsk":
        return modular_fsk(bits)
    if tipo == "8psk":
        return modular_8psk(bits)
    if tipo == "32qam":
        return modular_32qam(bits)
    raise ValueError("Modulação desconhecida: " + tipo)


def demodular(sinal, tipo):
    """Operação inversa de modular."""
    if tipo == "ask":
        return demodular_ask(sinal)
    if tipo == "fsk":
        return demodular_fsk(sinal)
    if tipo == "8psk":
        return demodular_8psk(sinal)
    if tipo == "32qam":
        return demodular_32qam(sinal)
    raise ValueError("Modulação desconhecida: " + tipo)
