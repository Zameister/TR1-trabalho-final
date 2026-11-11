# Camada Física e Meio de Comunicação

Arquivo: `CamadaFisica.py`

## Representação do sinal

Todo sinal é uma lista de amostras em Volts. A tensão de pico é `TENSAO = 1.0 V`.

- Banda-base: cada bit ocupa `AMOSTRAS_POR_BIT = 20` amostras.
- Portadora: cada símbolo ocupa `AMOSTRAS_POR_SIMBOLO = 40` amostras, e a portadora completa um número inteiro de ciclos dentro do símbolo (2 ciclos no ASK, 8PSK e 32-QAM; 2 e 4 ciclos no FSK). Com um número inteiro de ciclos, as somas de cos·cos e sin·sin no símbolo são conhecidas e a demodulação fica exata quando não há ruído.

## Modulação digital (banda-base)

Exemplo com os bits `1011` (níveis por bit, em Volts):

| Bit | NRZ-Polar | Manchester (1ª metade / 2ª metade) | Bipolar (AMI) |
|---|---|---|---|
| 1 | +1 | +1 / −1 | +1 |
| 0 | −1 | −1 / +1 | 0 |
| 1 | +1 | +1 / −1 | −1 |
| 1 | +1 | +1 / −1 | +1 |

- **NRZ-Polar**: o nível fica constante durante o bit inteiro. O receptor calcula a média das amostras do bit e decide 1 se ela for positiva.
- **Manchester**: é o XOR do NRZ com o clock, então todo bit tem uma transição no meio, o que ajuda o receptor a manter o sincronismo. O receptor compara a média da primeira metade com a da segunda.
- **Bipolar (AMI)**: o bit 0 vira 0 V e os bits 1 alternam entre +V e −V. Por causa dessa alternância a média do sinal fica perto de zero (sem componente contínua). O receptor decide 1 quando o módulo da média do bit passa de V/2.

## Modulação por portadora

Os moduladores recebem os bits como NRZ: o bit 1 e o bit 0 são levados à portadora como dois valores diferentes de amplitude, frequência ou fase. Cada símbolo é gerado por `A·cos(2π·f·n/N + φ)`.

- **ASK**: bit 1 → amplitude V; bit 0 → amplitude 0 (liga-desliga).
- **FSK**: bit 0 → 2 ciclos por símbolo; bit 1 → 4 ciclos por símbolo; amplitude V.
- **8PSK**: cada grupo de 3 bits escolhe uma de 8 fases (múltiplos de 45°). A ordem usa código Gray, para que fases vizinhas difiram em um único bit:

| Fase | 0° | 45° | 90° | 135° | 180° | 225° | 270° | 315° |
|---|---|---|---|---|---|---|---|---|
| Bits | 000 | 001 | 011 | 010 | 110 | 111 | 101 | 100 |

- **32-QAM**: cada grupo de 5 bits escolhe um ponto (I, Q) da constelação em cruz: I e Q em {−5, −3, −1, 1, 3, 5}, sem os quatro cantos (6×6 − 4 = 32 pontos). O símbolo transmitido é `(V/5)·(I·cos ωt − Q·sin ωt)`.

No 8PSK e no 32-QAM, quando a quantidade de bits não é múltipla de 3 ou de 5, completa-se com zeros no final (no máximo 4 bits). O demodulador devolve esses zeros e a camada de enlace os ignora, porque eles ficam depois do último quadro.

## Demodulação por correlação

O receptor multiplica cada símbolo recebido por um cosseno e por um seno da frequência da portadora e soma:

    I = (2/N)·Σ s[n]·cos(2π·f·n/N)
    Q = −(2/N)·Σ s[n]·sin(2π·f·n/N)

Para um símbolo `A·cos(ωt + φ)`, isso dá `I = A·cos φ` e `Q = A·sin φ`. A partir de (I, Q):

- **ASK**: amplitude `√(I² + Q²)` comparada com V/2;
- **FSK**: a frequência com maior energia `I² + Q²` decide o bit;
- **8PSK**: fase `atan2(Q, I)` arredondada para o múltiplo de 45° mais próximo;
- **32-QAM**: ponto da constelação mais próximo de (I, Q).

Somar N amostras também reduz o efeito do ruído, que tem média zero.

## Meio de comunicação

O meio soma a cada amostra, em Volts, um valor aleatório com distribuição normal `n(média, desvio padrão)` (`random.gauss`). A média desloca o sinal todo para cima ou para baixo; o desvio padrão controla a intensidade do ruído.

## Resultados com ruído

Taxa de bits errados para 3000 bits aleatórios, ruído com média 0:

| Desvio (V) | NRZ | Manchester | Bipolar | ASK | FSK | 8PSK | 32-QAM |
|---|---|---|---|---|---|---|---|
| 0,1 | 0% | 0% | 0% | 0% | 0% | 0% | 0% |
| 0,3 | 0% | 0% | 0% | 0% | 0% | 0% | 0,10% |
| 0,6 | 0% | 0% | 0% | 0,10% | 0% | 0,33% | 8,73% |
| 1,0 | 0% | 0% | 1,60% | 4,40% | 0,23% | 2,77% | 23,93% |
| 1,5 | 0,20% | 0,13% | 10,23% | 17,27% | 5,33% | 9,37% | 30,10% |

O 32-QAM é o primeiro a errar: transmite mais bits por símbolo, mas os pontos da constelação ficam a apenas 0,4 V de distância entre si, contra cerca de 0,77 V no 8PSK. O Bipolar erra antes do NRZ porque usa três níveis, e a distância entre 0 V e ±V é metade da distância entre +V e −V. No banda-base a média de 20 amostras por bit deixa NRZ e Manchester bem resistentes.

## Decisões tomadas

- Manchester como XOR do NRZ com o clock (1 = alto→baixo).
- Moduladores recebem os bits (NRZ) e não o sinal banda-base.
- Preenchimento com zeros no 8PSK e no 32-QAM, removido pela camada de enlace.
- Código Gray no 8PSK e constelação em cruz no 32-QAM.
