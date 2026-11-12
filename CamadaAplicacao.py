"""
Camada de Aplicação.

Converte o texto digitado no chat em bits (transmissor) e converte
os bits recebidos de volta em texto (receptor).

Convenção do projeto: bits são sempre uma lista de inteiros 0 ou 1,
com o bit mais significativo de cada byte primeiro.
Exemplo: "A" (65 = 01000001) -> [0, 1, 0, 0, 0, 0, 0, 1]
"""


def texto_para_bits(texto):
    """
    Transmissor: converte uma string em uma lista de bits.

    Cada caractere é codificado em bytes (UTF-8, que é igual à tabela
    ASCII para letras sem acento) e cada byte vira 8 bits, do mais
    significativo para o menos significativo.

    Entrada: texto (str)
    Saída: lista de 0/1 com tamanho múltiplo de 8
    """
    dados_bytes = texto.encode("utf-8")
    bits = []
    for valor_byte in dados_bytes:
        # Extrai os 8 bits do mais significativo (7) ao menos significativo (0)
        for deslocamento in range(7, -1, -1):
            bit = (valor_byte >> deslocamento) & 1
            bits.append(bit)
    return bits


def bits_para_texto(bits):
    """
    Receptor: converte uma lista de bits de volta em string.

    Os bits são lidos de 8 em 8. Se sobrarem menos de 8 bits no final,
    eles são ignorados. Bytes inválidos (por causa de ruído) viram o
    caractere de substituição em vez de gerar erro.

    Entrada: lista de 0/1
    Saída: texto (str)
    """
    # Descarta bits que sobrarem no final e não completam 1 byte
    total_bits_validos = (len(bits) // 8) * 8
    lista_bytes = bytearray()

    for inicio in range(0, total_bits_validos, 8):
        valor_byte = 0
        for bit in bits[inicio:inicio + 8]:
            valor_byte = (valor_byte << 1) | bit
        lista_bytes.append(valor_byte)

    return lista_bytes.decode("utf-8", errors="replace")
