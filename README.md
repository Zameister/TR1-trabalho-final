# Simulador TR1 — Camadas Física e de Enlace

Trabalho final de Teleinformática e Redes 1 (UnB).
Grupo: Arthur Souza Chagas, Luidgi e Isaac.

Simulador de uma comunicação entre transmissor e receptor passando pelas
camadas de aplicação (chat), enlace (enquadramento e controle de erros) e
física (codificação banda-base e modulação por portadora), com um meio de
comunicação que soma ruído gaussiano ao sinal em Volts.

## Como executar

Dependências (Ubuntu/Debian):

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 python3-matplotlib
```

Executar o simulador (abre a interface gráfica):

```bash
python3 Simulador.py
```

Executar os testes:

```bash
python3 testes.py
```

## Arquivos

| Arquivo | Conteúdo | Responsável |
|---|---|---|
| `Simulador.py` | Rotina principal: threads TX e RX, meio de comunicação entre elas | grupo |
| `CamadaAplicacao.py` | Texto ↔ bits | Isaac |
| `InterfaceGUI.py` | Janela GTK com configuração, chat, bits e gráficos | Isaac |
| `CamadaEnlace.py` | Enquadramento, detecção e correção de erros | Luidgi |
| `CamadaFisica.py` | Banda-base, modulação por portadora e meio com ruído | Arthur |
| `testes.py` | Testes de cada camada e da integração | grupo |

## Fluxo dos dados

```
TX: texto
    -> CamadaAplicacao.texto_para_bits
    -> CamadaEnlace.dividir_em_quadros
    -> CamadaEnlace.adicionar_controle_erro   (em cada quadro)
    -> CamadaEnlace.enquadrar                 (junta os quadros)
    -> CamadaFisica.codificar_banda_base      (sempre, para o gráfico)
    -> CamadaFisica.modular                   (se houver portadora)
    -> CamadaFisica.meio_comunicacao          (soma ruído n(média, desvio))

RX: sinal recebido
    -> CamadaFisica.decodificar_banda_base ou CamadaFisica.demodular
    -> CamadaEnlace.desenquadrar
    -> CamadaEnlace.verificar_controle_erro   (em cada quadro)
    -> CamadaAplicacao.bits_para_texto
```

## Convenções (valem para todo o código)

- **Bits**: sempre `list` de inteiros `0`/`1`, bit mais significativo primeiro.
- **Sinal**: sempre `list` de `float`, em Volts, uma amostra por posição.
- **Banda-base**: cada bit vira `AMOSTRAS_POR_BIT` amostras.
- **Portadora**: cada símbolo vira `AMOSTRAS_POR_SIMBOLO` amostras, com número inteiro de ciclos.
- **Quadros**: no transmissor todo quadro tem tamanho múltiplo de 8 bits em todas as etapas.
- **Preenchimento**: 8PSK e 32-QAM completam os bits com zeros (no máximo 4). O receptor devolve esses zeros e a camada de enlace os ignora.
- **Resultado da verificação de erro**: `(dados, situacao)`, com `situacao` em `"ok"`, `"corrigido"` ou `"erro_detectado"`; neste último caso `dados` é `None` e o quadro é descartado.
- **Robustez**: as funções do receptor nunca geram exceção por causa de ruído; no pior caso devolvem menos quadros ou quadros descartados.
- As assinaturas e docstrings das funções já existentes são o contrato entre as partes: não mudar sem combinar com o grupo.

## Decisões de projeto

Detalhes que o enunciado não especifica e que foram decididos pelo grupo:

1. **Ordem no enlace**: o controle de erro é calculado sobre os dados de cada quadro e o enquadramento vem por fora, para que o receptor consiga primeiro separar os quadros e depois verificar cada um.
2. **Banda-base x portadora**: o sinal banda-base é sempre gerado e mostrado. Se uma modulação por portadora for escolhida, é o sinal modulado que passa pelo meio; os moduladores recebem os bits como NRZ (bit 1 e bit 0 levados à portadora como níveis diferentes de amplitude, frequência ou fase).
3. **Paridade**: o bit de paridade ocupa 1 byte (sete zeros + paridade) para o quadro continuar múltiplo de 8.
4. **Checksum**: 16 bits, soma em complemento de 1 com wrap-around.
5. **CRC-32**: polinômio IEEE 802 (`0x04C11DB7`), divisão polinomial sem valor inicial e sem inversão final.
6. **Hamming**: Hamming(12,8) aplicado a cada byte; corrige 1 bit por bloco de 12.
7. **Entrelaçamento de bits**: cabeçalho de contagem + bits do quadro escritos em uma matriz de 8 colunas por linhas e lidos por colunas.
8. **Bipolar**: AMI (0 → 0 V; 1 alterna +V e −V).
9. **Manchester**: XOR do NRZ com o clock (1 → alto/baixo; 0 → baixo/alto).
10. **8PSK**: fases múltiplas de 45° com código Gray. **32-QAM**: constelação em cruz (6×6 sem os cantos).

## Organização do repositório

- `main`: sempre funcionando; só recebe código via Pull Request.
- `camada-fisica` (Arthur), `camada-enlace` (Luidgi), `aplicacao-interface` (Isaac).
- Cada um altera apenas os arquivos da sua parte. Mudanças em `Simulador.py`, `testes.py` ou neste README são combinadas com o grupo antes.
- Antes de abrir um Pull Request: `python3 testes.py` sem nenhum `[FALHOU]`.
