"""
Interface gráfica do simulador (GTK 3 + gráficos com matplotlib).

A janela segue a Figura 1 do enunciado:
    - configuração geral no topo (tamanho do quadro, tamanho do EDC,
      enquadramento, detecção/correção, modulação digital, modulação
      analógica e ruído: média e desvio padrão);
    - lado do transmissor (TX) à esquerda e do receptor (RX) à direita;
    - para cada camada (aplicação, enlace, física) são mostradas as
      saídas de bits e os gráficos dos sinais.

Esta interface não implementa nenhum protocolo: ela só lê as opções,
chama a função simular() do Simulador e mostra o resultado.
"""


def iniciar_interface(simular, config_padrao, opcoes, tamanho_edc):
    """
    Abre a janela principal e só retorna quando ela for fechada.

    Parâmetros (recebidos do Simulador.py):
        simular(texto, config) -> dict com as saídas de cada camada
            (as chaves estão descritas em Simulador.simular)
        config_padrao: dict com a configuração inicial
        opcoes: dict { chave_da_config: [(valor, texto_para_mostrar), ...] }
        tamanho_edc(tipo_controle_erro, tamanho_quadro) -> int (bits)
    """
    raise NotImplementedError("Implementar: iniciar_interface")
