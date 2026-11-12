"""
Camada de Enlace.

Transmissor:
    bits da aplicação -> dividir em quadros -> controle de erro em cada
    quadro -> enquadramento (junta todos os quadros em um fluxo de bits)

Receptor:
    fluxo de bits -> desenquadramento (separa os quadros) -> verificação
    ou correção de erro em cada quadro -> bits da aplicação

Convenções do projeto:
    - bits são sempre uma lista de inteiros 0 ou 1;
    - todo quadro tem tamanho múltiplo de 8 bits em todas as etapas
      do transmissor (o controle de erro completa com zeros se precisar);
    - o fluxo recebido pode ter até 7 bits extras de preenchimento no
      final (vindos da camada física) e pode estar corrompido por ruído:
      as funções do receptor nunca devem gerar exceção por causa disso.
"""

# Bytes especiais usados no enquadramento com flags.
FLAG = [0, 1, 1, 1, 1, 1, 1, 0]   # 0x7E
ESC = [0, 1, 1, 1, 1, 1, 0, 1]    # 0x7D

# Polinômio gerador CRC-32 do padrão IEEE 802 (x^32 + x^26 + ... + 1).
POLINOMIO_CRC32 = 0x104C11DB7

# Posições (começando em 1) dos bits de dados e de paridade no código
# de Hamming(12,8): as potências de 2 guardam a paridade.
POSICOES_PARIDADE_HAMMING = [1, 2, 4, 8]
POSICOES_DADOS_HAMMING = [3, 5, 6, 7, 9, 10, 11, 12]


# ---------------------------------------------------------------------
# Funções auxiliares
# ---------------------------------------------------------------------

def inteiro_para_bits(valor, quantidade_bits):
    """Converte um inteiro em uma lista de bits com tamanho fixo."""
    bits = []
    for posicao in range(quantidade_bits - 1, -1, -1):
        bits.append((valor >> posicao) & 1)
    return bits


def bits_para_inteiro(bits):
    """Converte uma lista de bits em inteiro (primeiro bit = mais significativo)."""
    valor = 0
    for bit in bits:
        valor = (valor << 1) | bit
    return valor


def dividir_em_quadros(bits, tamanho_quadro):
    """
    Divide os bits da aplicação em pedaços de no máximo
    tamanho_quadro bytes (o último pode ser menor).

    Entrada: bits (lista de 0/1, múltiplo de 8), tamanho_quadro (int, bytes)
    Saída: lista de quadros, cada quadro é uma lista de bits
    """
    if type(tamanho_quadro) is not int or not 1 <= tamanho_quadro <= 64:
        raise ValueError("tamanho_quadro deve ser um inteiro entre 1 e 64 bytes")

    tamanho_quadro_bits = tamanho_quadro * 8
    quadros = []

    for inicio in range(0, len(bits), tamanho_quadro_bits):
        quadros.append(bits[inicio:inicio + tamanho_quadro_bits])

    return quadros


# ---------------------------------------------------------------------
# Enquadramento 1: contagem de caracteres
# ---------------------------------------------------------------------

def enquadrar_contagem(quadros):
    """
    Cada quadro recebe um cabeçalho de 1 byte com a quantidade de bytes
    de dados do quadro, sem contar o próprio cabeçalho.

    Exemplo: quadro de 2 bytes -> [00000010] + byte1 + byte2

    Entrada: lista de quadros (listas de bits múltiplas de 8)
    Saída: fluxo de bits com todos os quadros em sequência
    """
    fluxo = []

    for quadro in quadros:
        if len(quadro) == 0:
            raise ValueError("quadro vazio não pode usar contagem")
        if len(quadro) % 8 != 0:
            raise ValueError("quadro deve ter tamanho múltiplo de 8 bits")

        quantidade_bytes = len(quadro) // 8
        if quantidade_bytes > 255:
            raise ValueError("quadro excede o limite de 255 bytes da contagem")

        cabecalho = inteiro_para_bits(quantidade_bytes, 8)
        fluxo += cabecalho + quadro

    return fluxo


def desenquadrar_contagem(fluxo):
    """
    Lê o cabeçalho, separa o quadro e pula para o próximo cabeçalho.
    Para quando faltam bits, quando o cabeçalho é zero ou quando ele
    aponta além dos bits restantes. O cabeçalho 1 é válido e indica um
    quadro com um byte de dados.

    Entrada: fluxo de bits
    Saída: lista de quadros (sem o cabeçalho)
    """
    quadros = []
    posicao = 0

    while posicao + 8 <= len(fluxo):
        cabecalho = fluxo[posicao:posicao + 8]
        quantidade_bytes = bits_para_inteiro(cabecalho)

        # Cabeçalho zero representa um quadro vazio e indica corrupção.
        if quantidade_bytes == 0:
            break

        quantidade_bits = quantidade_bytes * 8
        inicio_dados = posicao + 8
        fim_dados = inicio_dados + quantidade_bits
        if fim_dados > len(fluxo):
            break

        quadros.append(fluxo[inicio_dados:fim_dados])
        posicao = fim_dados

    return quadros


# ---------------------------------------------------------------------
# Enquadramento 2: entrelaçamento de bits
# ---------------------------------------------------------------------

def calcular_paridade_colunas(bits):
    """Calcula a paridade par das oito colunas da matriz de bits."""
    quantidade_linhas = len(bits) // 8
    paridade = [0] * 8

    for linha in range(quantidade_linhas):
        for coluna in range(8):
            paridade[coluna] ^= bits[linha * 8 + coluna]

    return paridade


def enquadrar_entrelacamento(quadros):
    """
    Cada quadro recebe um byte de paridade para cada coluna da matriz.
    O cabeçalho de contagem indica os bytes de dados e de paridade.

    Entrada: lista de quadros (listas de bits múltiplas de 8)
    Saída: fluxo de bits
    """
    quadros_com_paridade = []

    for quadro in quadros:
        if len(quadro) == 0:
            raise ValueError("quadro vazio não pode usar entrelaçamento")

        paridade = calcular_paridade_colunas(quadro)
        quadros_com_paridade.append(quadro + paridade)

    return enquadrar_contagem(quadros_com_paridade)


def desenquadrar_entrelacamento(fluxo):
    """
    Separa os quadros pelo cabeçalho de contagem, verifica a paridade das
    colunas e descarta quadros corrompidos.
    """
    quadros = []

    for quadro in desenquadrar_contagem(fluxo):
        if len(quadro) < 16:
            continue

        dados = quadro[:-8]
        paridade_recebida = quadro[-8:]
        paridade_calculada = calcular_paridade_colunas(dados)

        if paridade_calculada == paridade_recebida:
            quadros.append(dados)

    return quadros


# ---------------------------------------------------------------------
# Enquadramento 3: flags com inserção de bytes (byte stuffing)
# ---------------------------------------------------------------------

def enquadrar_insercao_bytes(quadros):
    """
    Cada quadro fica entre duas FLAGs (0x7E). Se um byte de dados for
    igual a FLAG ou a ESC (0x7D), um ESC é inserido antes dele.

    Exemplo: dados [0x41, 0x7E] -> FLAG 0x41 ESC 0x7E FLAG

    Entrada: lista de quadros (listas de bits múltiplas de 8)
    Saída: fluxo de bits
    """
    fluxo = []

    for quadro in quadros:
        fluxo += FLAG

        for inicio in range(0, len(quadro), 8):
            byte = quadro[inicio:inicio + 8]
            if byte == FLAG or byte == ESC:
                fluxo += ESC
            fluxo += byte

        fluxo += FLAG

    return fluxo


def desenquadrar_insercao_bytes(fluxo):
    """
    Lê o fluxo de byte em byte. Toda FLAG fecha o quadro atual (se ele
    não estiver vazio) e abre um novo. Um ESC faz o próximo byte ser
    tratado como dado. Bytes antes da primeira FLAG e bits que não
    completam um byte no final são ignorados.

    Entrada: fluxo de bits
    Saída: lista de quadros (sem FLAGs e sem ESCs inseridos)
    """
    quadros = []
    quadro_atual = []
    dentro_quadro = False
    escape = False

    for inicio in range(0, len(fluxo) - 7, 8):
        byte = fluxo[inicio:inicio + 8]

        if not dentro_quadro:
            if byte == FLAG:
                dentro_quadro = True
                quadro_atual = []
            continue

        if escape:
            quadro_atual += byte
            escape = False
        elif byte == ESC:
            escape = True
        elif byte == FLAG:
            if quadro_atual:
                quadros.append(quadro_atual)
            quadro_atual = []
        else:
            quadro_atual += byte

    return quadros


# ---------------------------------------------------------------------
# Enquadramento 4: flags com inserção de bits (bit stuffing)
# ---------------------------------------------------------------------

def enquadrar_insercao_bits(quadros):
    """
    Cada quadro fica entre duas FLAGs (01111110). Dentro dos dados,
    depois de cinco bits 1 seguidos, insere-se um bit 0.

    Entrada: lista de quadros (listas de bits)
    Saída: fluxo de bits
    """
    fluxo = []

    for quadro in quadros:
        fluxo += FLAG
        quantidade_uns = 0

        for bit in quadro:
            fluxo.append(bit)

            if bit == 1:
                quantidade_uns += 1
                if quantidade_uns == 5:
                    # O zero impede que a FLAG apareça dentro dos dados.
                    fluxo.append(0)
                    quantidade_uns = 0
            else:
                quantidade_uns = 0

        fluxo += FLAG

    return fluxo


def remover_bits_inseridos(bits):
    """Remove os zeros inseridos ou retorna None se faltar algum deles."""
    resultado = []
    quantidade_uns = 0
    posicao = 0

    while posicao < len(bits):
        bit = bits[posicao]
        resultado.append(bit)

        if bit == 1:
            quantidade_uns += 1
            if quantidade_uns == 5:
                posicao += 1
                if posicao >= len(bits) or bits[posicao] != 0:
                    return None
                quantidade_uns = 0
        else:
            quantidade_uns = 0

        posicao += 1

    return resultado


def desenquadrar_insercao_bits(fluxo):
    """
    Procura o padrão FLAG bit a bit. Toda FLAG fecha o quadro atual (se
    ele não estiver vazio) e abre um novo. Os bits entre duas FLAGs
    passam por remover_bits_inseridos.

    Entrada: fluxo de bits
    Saída: lista de quadros
    """
    quadros = []
    quadro_atual = []
    dentro_quadro = False
    posicao = 0

    while posicao <= len(fluxo) - len(FLAG):
        if fluxo[posicao:posicao + len(FLAG)] == FLAG:
            if dentro_quadro and quadro_atual:
                quadro = remover_bits_inseridos(quadro_atual)
                if quadro is not None:
                    quadros.append(quadro)

            dentro_quadro = True
            quadro_atual = []
            posicao += len(FLAG)
        else:
            if dentro_quadro:
                quadro_atual.append(fluxo[posicao])
            posicao += 1

    return quadros


# ---------------------------------------------------------------------
# Detecção de erros 1: bit de paridade par
# ---------------------------------------------------------------------

def adicionar_paridade_par(bits):
    """
    Acrescenta 1 byte no final: sete zeros e o bit de paridade.
    O bit de paridade deixa a quantidade total de bits 1 par.
    (Usa-se um byte inteiro para o quadro continuar múltiplo de 8.)
    """
    quantidade_uns = sum(bits)
    bit_paridade = quantidade_uns % 2
    return bits + [0] * 7 + [bit_paridade]


def verificar_paridade_par(bits):
    """
    Retorna (dados, "ok") se a quantidade de bits 1 for par,
    ou (None, "erro_detectado") caso contrário.
    """
    if len(bits) < 8 or len(bits) % 8 != 0:
        return None, "erro_detectado"

    if sum(bits) % 2 != 0:
        return None, "erro_detectado"

    return bits[:-8], "ok"


# ---------------------------------------------------------------------
# Detecção de erros 2: checksum
# ---------------------------------------------------------------------

def calcular_checksum(bits):
    """
    Checksum de 8 bits (soma em complemento de 1):
      1. completa com zeros até um múltiplo de 8 bits;
      2. soma as palavras de 8 bits; se passar de 8 bits, o "vai um"
         é somado de volta (wrap-around);
      3. o checksum é o complemento (inverte todos os bits) da soma.
    Retorna um inteiro de 8 bits.
    """
    soma = 0

    for inicio in range(0, len(bits), 8):
        segmento = bits[inicio:inicio + 8]
        segmento += [0] * (8 - len(segmento))
        soma += bits_para_inteiro(segmento)
        soma = (soma & 0xFF) + (soma >> 8)

    return (~soma) & 0xFF


def adicionar_checksum(bits):
    """Acrescenta os 8 bits do checksum no final do quadro."""
    checksum = calcular_checksum(bits)
    return bits + inteiro_para_bits(checksum, 8)


def verificar_checksum(bits):
    """
    Soma os dados e o checksum recebido em complemento de 1.
    Aceita quando o complemento da soma total é zero.
    Retorna (dados, "ok") ou (None, "erro_detectado").
    """
    if len(bits) < 16 or len(bits) % 8 != 0:
        return None, "erro_detectado"

    if calcular_checksum(bits) != 0:
        return None, "erro_detectado"

    return bits[:-8], "ok"


# ---------------------------------------------------------------------
# Detecção de erros 3: CRC-32 (IEEE 802)
# ---------------------------------------------------------------------

def resto_divisao_crc(bits):
    """Retorna os 32 bits restantes da divisão pelo gerador do CRC."""
    gerador = inteiro_para_bits(POLINOMIO_CRC32, 33)
    trabalho = bits[:]

    if len(trabalho) < 33:
        return ([0] * (32 - len(trabalho)) + trabalho)[-32:]

    for posicao in range(len(trabalho) - 32):
        if trabalho[posicao] == 1:
            for deslocamento in range(33):
                trabalho[posicao + deslocamento] ^= gerador[deslocamento]

    return trabalho[-32:]


def calcular_crc32(bits):
    """
    Divisão polinomial (XOR) dos dados seguidos de 32 zeros pelo
    polinômio gerador de 33 bits. O resto (32 bits) é o CRC.
    Versão de sala de aula: sem valor inicial e sem inversão final.
    Retorna uma lista de 32 bits.
    """
    bits_com_zeros = bits + [0] * 32
    return resto_divisao_crc(bits_com_zeros)


def adicionar_crc32(bits):
    """Acrescenta os 32 bits do CRC no final do quadro."""
    return bits + calcular_crc32(bits)


def verificar_crc32(bits):
    """
    Divide o quadro completo (dados e CRC recebido) pelo gerador.
    Aceita quando o resto da divisão é zero.
    Retorna (dados, "ok") ou (None, "erro_detectado").
    """
    if len(bits) <= 32 or len(bits) % 8 != 0:
        return None, "erro_detectado"

    if resto_divisao_crc(bits) != [0] * 32:
        return None, "erro_detectado"

    return bits[:-32], "ok"


# ---------------------------------------------------------------------
# Correção de erros: código de Hamming(12,8)
# ---------------------------------------------------------------------

def codificar_hamming_byte(byte):
    """
    Codifica 8 bits de dados em 12 bits. As posições 1, 2, 4 e 8 guardam
    paridades; cada paridade p cobre as posições cujo número tem o bit p
    ligado (paridade par).
    """
    if len(byte) != 8 or any(bit not in (0, 1) for bit in byte):
        return []

    codigo = [0] * 12

    for posicao, bit in zip(POSICOES_DADOS_HAMMING, byte):
        codigo[posicao - 1] = bit

    for posicao_paridade in POSICOES_PARIDADE_HAMMING:
        soma = 0
        for posicao in range(1, 13):
            if posicao & posicao_paridade:
                soma ^= codigo[posicao - 1]
        codigo[posicao_paridade - 1] = soma

    return codigo


def decodificar_hamming_bloco(bloco):
    """
    Recebe 12 bits e calcula a síndrome (soma das paridades que falharam).
    Síndrome 0: sem erro. Síndrome de 1 a 12: inverte o bit daquela posição.
    Síndrome maior que 12: erro que não pode ser corrigido.
    Retorna (8 bits de dados, situação), situação em "ok", "corrigido"
    ou "erro_detectado".
    """
    if len(bloco) != 12 or any(bit not in (0, 1) for bit in bloco):
        return None, "erro_detectado"

    sindrome = 0
    for posicao_paridade in POSICOES_PARIDADE_HAMMING:
        soma = 0
        for posicao in range(1, 13):
            if posicao & posicao_paridade:
                soma ^= bloco[posicao - 1]
        if soma != 0:
            sindrome += posicao_paridade

    if sindrome > 12:
        return None, "erro_detectado"

    situacao = "ok"
    bloco_corrigido = bloco[:]
    if sindrome != 0:
        bloco_corrigido[sindrome - 1] ^= 1
        situacao = "corrigido"

    dados = []
    for posicao in POSICOES_DADOS_HAMMING:
        dados.append(bloco_corrigido[posicao - 1])

    return dados, situacao


def adicionar_hamming(bits):
    """
    Codifica cada byte em 12 bits e completa o resultado com zeros até
    um múltiplo de 8 (sobram 0 ou 4 bits de preenchimento).
    """
    if len(bits) % 8 != 0:
        return []

    resultado = []
    for inicio in range(0, len(bits), 8):
        resultado += codificar_hamming_byte(bits[inicio:inicio + 8])

    while len(resultado) % 8 != 0:
        resultado.append(0)

    return resultado


def verificar_hamming(bits):
    """
    Decodifica cada bloco de 12 bits e valida os quatro zeros de
    preenchimento, quando presentes. Retorna (dados, "ok"), (dados,
    "corrigido") se algum bit foi corrigido, ou
    (None, "erro_detectado").
    """
    if len(bits) < 12 or len(bits) % 8 != 0:
        return None, "erro_detectado"

    resto = len(bits) % 12
    if resto not in (0, 4):
        return None, "erro_detectado"
    if resto == 4 and bits[-4:] != [0, 0, 0, 0]:
        return None, "erro_detectado"

    dados = []
    situacao = "ok"
    quantidade_blocos = len(bits) // 12

    for indice in range(quantidade_blocos):
        inicio = indice * 12
        bloco, situacao_bloco = decodificar_hamming_bloco(bits[inicio:inicio + 12])
        if situacao_bloco == "erro_detectado":
            return None, "erro_detectado"

        dados += bloco
        if situacao_bloco == "corrigido":
            situacao = "corrigido"

    if not dados:
        return None, "erro_detectado"

    return dados, situacao


# ---------------------------------------------------------------------
# Funções chamadas pelo Simulador (escolhem o protocolo pelo nome)
# ---------------------------------------------------------------------

def adicionar_controle_erro(bits, tipo):
    """tipo: "paridade", "checksum", "crc" ou "hamming"."""
    if tipo == "paridade":
        return adicionar_paridade_par(bits)
    if tipo == "checksum":
        return adicionar_checksum(bits)
    if tipo == "crc":
        return adicionar_crc32(bits)
    if tipo == "hamming":
        return adicionar_hamming(bits)
    raise ValueError("Tipo de controle de erro desconhecido: " + tipo)


def verificar_controle_erro(bits, tipo):
    """
    Retorna (dados, situacao). situacao é "ok", "corrigido" ou
    "erro_detectado"; quando é "erro_detectado", dados é None
    (o quadro é descartado).
    """
    if tipo == "paridade":
        return verificar_paridade_par(bits)
    if tipo == "checksum":
        return verificar_checksum(bits)
    if tipo == "crc":
        return verificar_crc32(bits)
    if tipo == "hamming":
        return verificar_hamming(bits)
    raise ValueError("Tipo de controle de erro desconhecido: " + tipo)


def enquadrar(quadros, tipo):
    """tipo: "contagem", "entrelacamento", "bytes" ou "bits"."""
    if tipo == "contagem":
        return enquadrar_contagem(quadros)
    if tipo == "entrelacamento":
        return enquadrar_entrelacamento(quadros)
    if tipo == "bytes":
        return enquadrar_insercao_bytes(quadros)
    if tipo == "bits":
        return enquadrar_insercao_bits(quadros)
    raise ValueError("Tipo de enquadramento desconhecido: " + tipo)


def desenquadrar(fluxo, tipo):
    """Retorna a lista de quadros encontrados no fluxo de bits."""
    if tipo == "contagem":
        return desenquadrar_contagem(fluxo)
    if tipo == "entrelacamento":
        return desenquadrar_entrelacamento(fluxo)
    if tipo == "bytes":
        return desenquadrar_insercao_bytes(fluxo)
    if tipo == "bits":
        return desenquadrar_insercao_bits(fluxo)
    raise ValueError("Tipo de enquadramento desconhecido: " + tipo)


def tamanho_edc(tipo, tamanho_quadro):
    """
    Quantidade de bits de redundância (EDC) por quadro, mostrada na
    interface. tamanho_quadro é o tamanho máximo dos dados em bytes.
    """
    if tipo == "paridade":
        return 1
    if tipo == "checksum":
        return 8
    if tipo == "crc":
        return 32
    if tipo == "hamming":
        return 4 * tamanho_quadro
    return 0
