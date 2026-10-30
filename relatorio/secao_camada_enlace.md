# Camada de Enlace

## 1. Visão geral

A Camada de Enlace organiza os bits recebidos da aplicação em quadros e prepara esses quadros para a transmissão pela camada física. No transmissor, os dados são divididos em quadros, cada quadro recebe o controle de erro escolhido e, em seguida, passa por um mecanismo de enquadramento. No receptor, o fluxo recebido é separado novamente em quadros; só então o controle de erro é verificado ou corrigido.

Essa separação permite distinguir os limites dos quadros mesmo quando o meio de comunicação acrescenta ruído ou bits de preenchimento. O controle de erro acrescenta redundância aos dados para detectar alterações ou, no caso do Hamming, corrigir um erro simples.

O contrato entre transmissor e receptor usa listas de bits, com `0` e `1` em ordem do mais significativo para o menos significativo. Os resultados da verificação têm o formato `(dados, situacao)`, em que a situação pode ser `"ok"`, `"corrigido"` ou `"erro_detectado"`.

## 2. Enquadramento

### 2.1 Contagem de caracteres

Na contagem de caracteres, cada quadro começa com um cabeçalho de um byte. O valor do cabeçalho é exclusivamente a quantidade de bytes de dados que vem depois dele; o próprio cabeçalho não é contado. Essa decisão segue o slide 28 da aula 08 e a atualização do README.

Por exemplo, para o quadro `01 02 03`:

```text
dados:       01 02 03
cabeçalho:   03
fluxo:       03 01 02 03
```

Para dois quadros, `01 02 03` e `04 06 07 08`, o fluxo é:

```text
03 01 02 03 04 04 06 07 08
```

No transmissor, `enquadrar_contagem` calcula `len(quadro) / 8`, converte esse valor para oito bits e concatena o cabeçalho com os dados. Como o campo tem oito bits, são aceitos quadros de 1 a 255 bytes; quadros vazios, maiores que 255 bytes ou que não estejam alinhados em bytes são rejeitados com `ValueError`. No receptor, `desenquadrar_contagem` lê oito bits por vez, calcula quantos bits de dados devem ser consumidos e avança até o próximo cabeçalho. Cabeçalho zero e quadro que ultrapassa o fluxo disponível interrompem o processamento sem gerar exceção; bits residuais menores que um byte no fim são ignorados.

A principal limitação é a dependência do cabeçalho: se sua contagem for alterada, o receptor pode perder o alinhamento dos quadros seguintes. O método não possui um marcador independente para recuperar essa sincronização.

### 2.2 Entrelaçamento com paridade por coluna

O entrelaçamento implementado segue os slides 23 e 24 da aula 09. Os bytes de dados formam uma matriz, com um byte por linha e oito bits por linha. As linhas são transmitidas na ordem original. Depois delas, é acrescentada uma última linha com a paridade par de cada coluna.

Exemplo com dois bytes:

```text
dados:       A5 = 10100101
             3C = 00111100

paridade:    A5 XOR 3C = 10011001 = 99

cabeçalho:   03       (2 bytes de dados + 1 byte de paridade)
fluxo:       03 A5 3C 99
```

Cada coluna tem quantidade par de bits `1` quando o byte `99` é considerado. No transmissor, `calcular_paridade_colunas` calcula o XOR de cada coluna e `enquadrar_entrelacamento` acrescenta o byte resultante antes de aplicar a contagem de caracteres.

No receptor, `desenquadrar_entrelacamento` reutiliza a contagem, separa o último byte como paridade recebida, recalcula a paridade dos bytes anteriores e compara os dois resultados. Se alguma coluna não coincidir, o quadro é descartado; se todas coincidirem, somente os dados originais são devolvidos. Como o cabeçalho também conta o byte de paridade, um quadro entrelaçado pode conter no máximo 254 bytes de dados.

Essa abordagem substituiu a transposição de bits que existia inicialmente. O objetivo é espalhar os bits de um erro em rajada entre colunas diferentes, permitindo que a paridade por coluna detecte a alteração. As funções antigas `entrelacar_bits` e `desentrelacar_bits` não fazem parte da implementação atual nem são referenciadas pelo código.

### 2.3 Flags e inserção de bytes

Nesse protocolo, cada quadro é delimitado pela `FLAG` `0x7E`. Como um byte de dados igual à flag não pode ser confundido com um delimitador, o transmissor insere um `ESC` `0x7D` antes de qualquer byte de dados igual a `0x7E` ou `0x7D`.

Exemplo:

```text
dados:   41 7E 7D
fluxo:   7E 41 7D 7E 7D 7D 7E
         ^                    ^
         FLAG                 FLAG
```

O receptor lê o fluxo em grupos de oito bits, ignora bytes anteriores à primeira flag, remove o `ESC` que precede um byte protegido e encerra o quadro ao encontrar a próxima flag. O `ESC` também precisa ser escapado quando aparece nos dados; caso contrário, um `ESC` original poderia ser confundido com a indicação de que o byte seguinte foi inserido.

### 2.4 Flags e inserção de bits

O protocolo de inserção de bits usa a flag `01111110`. Dentro dos dados, depois de cinco bits `1` consecutivos, o transmissor insere um `0`. O receptor procura a flag bit a bit e remove esses zeros inseridos antes de devolver o quadro.

Para o byte `11111111`:

```text
flag:       01111110
dados:      11111111
com inserção: 111110111
flag:       01111110
```

O zero inserido impede que os dados formem seis bits `1` consecutivos e, portanto, impede que a sequência de flag apareça dentro do quadro. No receptor, após cinco bits `1`, `remover_bits_inseridos` exige esse zero obrigatório. Se ele estiver ausente, o quadro malformado é descartado sem devolver dados parciais nem lançar exceção.

## 3. Detecção de erros

### 3.1 Paridade par

Na paridade par, o transmissor conta os bits `1` dos dados. Ao final, acrescenta um byte formado por sete zeros e um bit de paridade. Esse último bit vale `0` quando a quantidade de `1` já é par e `1` quando ela é ímpar.

Assim, o acréscimo físico é de um byte, mas somente um dos oito bits contém informação de paridade; os outros sete são preenchimento para manter o quadro alinhado em bytes.

Por exemplo:

```text
dados:          10110011   (5 bits 1)
byte de EDC:    00000001
quadro:         10110011 00000001
```

O total de bits `1` no quadro é par. No receptor, a soma dos bits do quadro inteiro é verificada. Se for ímpar, o quadro retorna `(None, "erro_detectado")`; se for par, o último byte é removido e os dados retornam com situação `"ok"`.

A paridade detecta alterações simples e, em geral, qualquer quantidade ímpar de bits alterados. Ela não identifica a posição do erro e não detecta uma alteração de dois bits que preserve a paridade.

### 3.2 Checksum de 8 bits

O checksum segue os slides 26 e 27 da aula 09, adaptados para segmentos de oito bits. O transmissor soma todos os segmentos usando complemento de 1: o carry que ultrapassa oito bits é somado novamente ao resultado. Depois, todos os bits da soma são invertidos e o complemento de oito bits é anexado ao quadro.

Exemplo dos slides:

```text
  10101001  (A9)
+ 00111001  (39)
  --------
  11100010  (E2)
```

O complemento de `11100010` é:

```text
checksum = 00011101  (1D)
```

O quadro transmitido é `10101001 00111001 00011101`. No receptor, os três segmentos são somados, incluindo o próprio checksum:

```text
  10101001
+ 00111001
+ 00011101
  --------
  11111111
```

O complemento de `11111111` é `00000000`, portanto os dados são aceitos. Se a soma complementada for diferente de zero, o quadro é descartado.

O checksum é simples e detecta muitas alterações, mas não garante a detecção de todas as combinações de erros. O código utiliza segmentos de oito bits e acrescenta exatamente oito bits de redundância.

### 3.3 CRC-32

O CRC usa divisão polinomial binária por XOR, conforme os slides 31 e 32 da aula 09. O gerador usado pelo código é `0x104C11DB7`, representado por 33 bits:

```text
100000100110000010001110110110111
```

No transmissor, 32 zeros são acrescentados temporariamente aos dados. A divisão percorre o quadro da esquerda para a direita; quando o bit atual é `1`, os 33 bits do gerador são aplicados com XOR. Os 32 bits restantes são anexados aos dados.

Um exemplo mínimo compatível com a implementação usa a mensagem de um bit `1`. O dividendo temporário é `1` seguido de 32 zeros. O primeiro XOR usa o gerador de 33 bits; os 32 bits restantes são:

```text
resto = 00000100110000010001110110110111
      = 0x04C11DB7
```

O teste do projeto verifica justamente esse caso. No receptor, o quadro inteiro, já contendo dados e CRC, é dividido pelo mesmo gerador. Resto formado por 32 zeros significa situação `"ok"`; qualquer outro resto produz `"erro_detectado"`.

O CRC é mais robusto que a paridade e o checksum para erros em rajada. Com esse gerador de grau 32, a propriedade teórica é detectar erros em rajada de até 32 bits, desde que as condições usuais do polinômio sejam atendidas. A implementação não corrige erros: apenas aceita ou descarta o quadro.

## 4. Correção de erros: Hamming (12,8)

O código de Hamming usado no projeto adapta a regra de Hamming(11,7) dos slides da aula 09 para oito bits de dados. Cada bloco tem 12 posições numeradas a partir de 1:

```text
posição:  1  2  3  4  5  6  7  8  9  10 11 12
conteúdo: P1 P2 D1 P4 D2 D3 D4 P8 D5 D6 D7 D8
```

As posições 1, 2, 4 e 8 contêm paridades pares. Cada paridade cobre as posições cujo número tem o bit correspondente ativado em sua representação binária.

### Exemplo de codificação e correção

Para os dados `11010010`, os bits são distribuídos nas posições de dados. O resultado codificado é:

```text
dados:       11010010
código:      011010110010
```

As paridades são `P1=0`, `P2=1`, `P4=0` e `P8=1`.

Suponha que o bit da posição 5 seja invertido durante a transmissão:

```text
recebido:    011000110010
```

Ao recalcular as quatro verificações, falham as paridades das posições 1 e 4. A síndrome é:

```text
síndrome = 1 + 4 = 5
```

Como a síndrome está entre 1 e 12, o receptor inverte o bit da posição 5. Depois da correção, extrai as posições 3, 5, 6, 7, 9, 10, 11 e 12 e recupera `11010010` com situação `"corrigido"`.

No transmissor, `adicionar_hamming` acrescenta quatro bits de paridade a cada byte, formando 12 bits, e acrescenta ainda quatro zeros quando os blocos de 12 bits não formam um múltiplo de oito. No receptor, `verificar_hamming` valida que esses quatro bits de preenchimento continuam iguais a zero antes de processar os blocos de 12 bits; preenchimento alterado produz `"erro_detectado"`. Se algum bloco for corrigido, a situação geral é `"corrigido"`; se todos estiverem corretos, é `"ok"`; entradas inválidas ou blocos com síndrome acima de 12 são descartados.

Hamming(12,8) corrige um erro simples por bloco. Sem uma paridade global adicional, não garante a detecção de todos os erros de dois bits: algumas combinações podem produzir uma síndrome que parece indicar outro bit.

## 5. Integração e decisões de projeto

O fluxo implementado em `Simulador.py` é:

1. `dividir_em_quadros` separa os bits da aplicação em quadros cujo tamanho máximo configurado deve ser um número inteiro entre 1 e 64 bytes; valores fora desse intervalo são rejeitados com `ValueError`.
2. `adicionar_controle_erro` acrescenta paridade, checksum, CRC ou Hamming em cada quadro.
3. `enquadrar` junta os quadros no fluxo usando contagem, entrelaçamento, inserção de bytes ou inserção de bits.
4. A camada física codifica, modula quando necessário e envia o sinal pelo meio ruidoso.
5. O receptor decodifica ou demodula o sinal e chama `desenquadrar`.
6. `verificar_controle_erro` verifica ou corrige cada quadro separado.
7. Os dados aceitos são concatenados e devolvidos à camada de aplicação.

O controle de erro é calculado antes do enquadramento porque pertence ao conteúdo de cada quadro. Assim, o receptor primeiro recupera os limites dos quadros e depois verifica exatamente os dados e a redundância correspondentes àquele quadro. Calcular o controle sobre o fluxo já enquadrado misturaria cabeçalhos, flags ou bytes inseridos com os dados protegidos.

As principais decisões do grupo foram:

- contagem sem incluir o próprio cabeçalho, conforme o slide 28 da aula 08;
- paridade par calculada como um bit, conforme o slide 18 da aula 09; o acondicionamento desse bit no fim de um byte com sete zeros foi uma decisão do grupo para preservar o alinhamento em bytes;
- checksum de oito bits com complemento de 1, conforme os slides 26 e 27 da aula 09;
- CRC por divisão XOR e aceitação por resto zero, conforme os slides 31 e 32 da aula 09;
- Hamming(12,8) baseado na regra de Hamming(11,7), com paridades em posições potência de dois;
- entrelaçamento com um byte de paridade par por coluna, conforme os slides 23 e 24 da aula 09;
- até sete bits residuais acrescentados pela camada física podem ser ignorados pelos mecanismos de enquadramento que trabalham em bytes; esse resíduo é distinto do preenchimento interno do Hamming, cujos quatro bits são validados pelo receptor.

Os valores retornados por `tamanho_edc` representam a redundância informativa: um bit para paridade, oito bits para checksum, 32 bits para CRC e quatro bits por byte no Hamming. Eles não representam necessariamente todo o aumento físico do fluxo: a paridade é enviada dentro de um byte e o Hamming pode acrescentar zeros de preenchimento.

## 6. Testes e resultados

Os testes da camada de enlace cobrem exemplos exatos dos slides, ida e volta de quadros, dados especiais, fluxos corrompidos e controles de erro. Foram aprovados:

- contagem de caracteres, incluindo o exemplo do slide 28;
- entrelaçamento, incluindo o exemplo dos slides 23–24 e a detecção de erro em rajada;
- inserção de bytes e inserção de bits;
- ida e volta, dados especiais e fluxo corrompido dos quatro enquadramentos;
- exemplo, ida e volta e detecção de erro para paridade, checksum, CRC e Hamming;
- codificação e correção do exemplo de Hamming da aula 09.

Na última execução, a suíte apresentou **32 testes OK, 0 falhas e 15 pendentes**. As pendências correspondem à aplicação, à camada física e aos testes de integração que ainda dependem dessas partes ou não são executados como aprovados no estado atual do projeto. Portanto, esse resultado não significa que todos os testes do simulador estejam concluídos.

## 7. Dificuldades e limitações

Durante a implementação, a contagem foi ajustada para seguir o exemplo dos slides: o primeiro quadro `3 1 2 3` começa com `3`, e não com `4`. O entrelaçamento também precisou ser substituído: a transposição anterior não correspondia aos slides, que usam as linhas originais e uma última linha de paridade por coluna.

O checksum foi atualizado de uma especificação antiga de 16 bits para a regra atual de segmentos e redundância de oito bits. A função `tamanho_edc("checksum", ...)` acompanha essa decisão e retorna 8.

Há uma observação de manutenção no código: a função `tamanho_edc("paridade", ...)` retorna 1 porque representa o único bit informativo de redundância, embora o transmissor envie esse bit dentro de um byte com sete zeros.

As validações de robustez rejeitam tamanhos máximos de quadro fora do intervalo de 1 a 64 bytes, quadros de contagem vazios, desalinhados ou acima de 255 bytes, sequências de Bit Stuffing sem o zero obrigatório e preenchimento de Hamming diferente de zero. Essas rejeições evitam truncamento silencioso e aceitação de quadros malformados.

Por fim, Hamming corrige apenas um erro simples por bloco. Erros múltiplos não devem ser tratados como se fossem sempre detectados ou corrigidos, e os testes e a documentação mantêm essa limitação explícita.
