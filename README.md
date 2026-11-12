# Simulador TR1 — Camadas Física e de Enlace

Trabalho final de Teleinformática e Redes 1 (UnB).
Grupo:

| Integrante | Matrícula | Responsabilidade principal |
|---|---|---|
| Luidgi Varela Carneiro | 231011669 | Camada de Enlace; preparação e integração da versão conjunta |
| Arthur Souza Chagas | 221037385 | Camada Física e meio de comunicação com ruído |
| Isaac Junior Araujo Gomes | 231025270 | Camada de Aplicação e interface GTK |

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

Executar o experimento reproduzível com ruído (sem criar arquivos):

```bash
python3 -B experimento_ruido.py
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
| `experimento_ruido.py` | Transmissões repetidas com semente fixa e níveis de ruído | grupo |
| `relatorio/relatorio_final.tex` e `.pdf` | Fonte e relatório final para revisão | grupo |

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
3. **Contagem de caracteres**: o cabeçalho de 1 byte guarda só a quantidade de bytes de dados, sem contar o próprio cabeçalho (exemplo `3 1 2 3 | 4 4 6 7 8` do slide 28 da aula 08).
4. **Paridade**: paridade par (slide 18 da aula 09). O bit é enviado no fim de 1 byte (sete zeros + paridade) para o quadro continuar múltiplo de 8; os zeros não alteram a paridade.
5. **Checksum**: algoritmo dos slides 26 e 27 da aula 09, com segmentos de 8 bits: o transmissor soma os segmentos em complemento de 1 (wrap-around) e envia o complemento da soma; o receptor soma tudo, inclusive o checksum, complementa e aceita se der zero.
6. **CRC-32**: polinômio IEEE 802 (`0x04C11DB7`); divisão por XOR como nos slides 31 e 32 da aula 09 (dados + 32 zeros no transmissor; no receptor, o quadro inteiro dividido pelo gerador tem que deixar resto zero).
7. **Hamming**: mesma regra do Hamming(11,7) dos slides (paridades nas posições potência de 2, paridade par), aplicada a blocos de 8 bits, ou seja, Hamming(12,8); corrige 1 bit por bloco.
8. **Entrelaçamento**: como no slide 23 da aula 09: os dados do quadro formam uma matriz (um byte por linha), as linhas são enviadas de cima para baixo e da esquerda para a direita e a última linha leva a paridade par de cada coluna. O receptor recalcula a paridade das colunas e descarta o quadro se alguma não bater. Por ser um método de enquadramento no enunciado, cada quadro começa com o cabeçalho de contagem.
9. **Bipolar**: AMI (0 → 0 V; 1 alterna +V e −V).
10. **Manchester**: XOR do NRZ com o clock (1 → alto/baixo; 0 → baixo/alto).
11. **8PSK**: fases múltiplas de 45° com código Gray. **32-QAM**: constelação em cruz (6×6 sem os cantos).

## Organização do repositório

- `main`: sempre funcionando; só recebe código via Pull Request.
- `camada-fisica` (Arthur), `camada-enlace` (Luidgi), `aplicacao-interface` (Isaac).
- Cada um altera apenas os arquivos da sua parte. Mudanças em `Simulador.py`, `testes.py` ou neste README são combinadas com o grupo antes.
- Antes de abrir um Pull Request: `python3 testes.py` sem nenhum `[FALHOU]`.
