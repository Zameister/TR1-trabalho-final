# Simulador TR1

Trabalho final de Teleinformática e Redes 1 da Universidade de Brasília. O simulador mostra o caminho de uma mensagem de texto pelo transmissor, pelo meio com ruído e pelo receptor. A interface gráfica foi feita com GTK 3 e apresenta bits, quadros, estados de recepção e sinais elétricos.

## Funcionalidades implementadas

- Chat de texto: codificação UTF-8 em bits e recuperação da mensagem no receptor.
- Quatro enquadramentos: contagem de caracteres, entrelaçamento com paridade por coluna, inserção de bytes e inserção de bits.
- Quatro controles de erro: paridade par, checksum de 8 bits, CRC-32 e Hamming variável por quadro.
- Três codificações de banda-base: NRZ-Polar, Manchester e Bipolar (AMI).
- Quatro modulações por portadora: ASK, FSK, 8PSK e 32-QAM; também é possível transmitir sem portadora.
- Meio de comunicação com amostras de tensão em volts e ruído gaussiano de média e desvio padrão configuráveis.
- Interface GTK 3 com configuração dos protocolos, histórico RX, estados dos quadros e gráficos TX/RX.

O programa simula o percurso das camadas no mesmo computador; não estabelece uma conexão de rede entre máquinas.

## Arquitetura e fluxo TX → RX

`Simulador.py` integra as camadas e inicia uma thread transmissora e outra receptora. Uma fila transporta o sinal entre elas.

```text
TX: texto → CamadaAplicacao.texto_para_bits
          → CamadaEnlace.dividir_em_quadros
          → CamadaEnlace.adicionar_controle_erro (por quadro)
          → CamadaEnlace.enquadrar
          → CamadaFisica.codificar_banda_base (sempre, para o gráfico)
          → CamadaFisica.modular (se houver portadora)
          → CamadaFisica.meio_comunicacao (sinal em V + ruído)
RX: sinal → CamadaFisica.decodificar_banda_base ou demodular
          → CamadaEnlace.desenquadrar
          → CamadaEnlace.verificar_controle_erro (por quadro)
          → CamadaAplicacao.bits_para_texto
```

O controle de erro é acrescentado a cada quadro **antes** do enquadramento. No RX, o desenquadramento vem antes da verificação de erro. Se uma portadora for escolhida, ela recebe os bits enquadrados diretamente e seu sinal é enviado ao meio; a banda-base continua calculada para o gráfico.

### Convenções entre as camadas

- Bits são listas de inteiros `0` e `1`, com o bit mais significativo de cada byte primeiro. O texto usa UTF-8.
- Sinais são listas de amostras numéricas em volts: `AMOSTRAS_POR_BIT` por bit em banda-base ou `AMOSTRAS_POR_SIMBOLO` por símbolo na portadora, com número inteiro de ciclos por símbolo.
- No TX, os quadros permanecem múltiplos de oito bits. 8PSK e 32-QAM podem acrescentar até quatro zeros para completar o último símbolo; o desenquadramento ignora essa sobra.
- A verificação de erro retorna `(dados, situacao)`: `ok`, `corrigido` ou `erro_detectado`. Neste último caso, `dados` é `None` e o quadro é descartado.

### Decisões técnicas documentadas

- **Contagem:** um cabeçalho de um byte informa somente os bytes que vêm depois dele. Exemplo: `3 1 2 3 | 4 4 6 7 8`.
- **Entrelaçamento:** cada byte forma uma linha de oito colunas; uma linha final contém a paridade par de cada coluna. O quadro também recebe cabeçalho de contagem. Se a paridade por coluna falhar, o quadro é descartado antes de chegar ao Hamming.
- **Paridade par:** o bit de paridade ocupa o último lugar de um byte com sete zeros iniciais. A interface informa um bit de EDC, mas oito bits são transmitidos.
- **Checksum:** soma de segmentos de oito bits em complemento de um, com retorno do carry; o receptor inclui o checksum recebido na soma.
- **CRC-32:** divisão binária por XOR com o polinômio IEEE 802 `0x104C11DB7`. A versão de sala de aula não usa valor inicial nem inversão final.
- **Hamming variável:** cada quadro de dados forma um bloco. Para `m` bits de dados, usa o menor `r` que satisfaz `2^r >= m + r + 1`. Os bits de paridade ficam nas posições 1, 2, 4, 8, ...; XOR calcula a paridade, AND seleciona as posições cobertas, e a síndrome localiza um bit alterado. O código é completado com zeros até um byte. Após o desenquadramento, o receptor deduz `m` pelo comprimento recebido e pelo limite de bytes configurado, inclusive no último quadro menor. O EDC mostrado na interface é a quantidade de bits de paridade para um quadro cheio; o último pode usar menos. Erros múltiplos no mesmo bloco não têm correção garantida: dois bits invertidos podem até produzir uma síndrome que aponta incorretamente para um terceiro bit.
- **Banda-base:** Manchester usa XOR do NRZ com o clock; Bipolar usa AMI (`0 → 0 V`, `1` alterna entre `+V` e `−V`).
- **Portadora:** 8PSK usa oito fases em passos de 45° com código Gray; 32-QAM usa uma constelação em cruz de 6 × 6 pontos sem os quatro cantos.

Os algoritmos dos protocolos são implementados no projeto, sem bibliotecas externas de CRC ou modulação. As assinaturas das funções entre camadas constituem o contrato de integração.

## Requisitos e dependências

- Python 3 para executar o simulador e os testes.
- GTK 3, PyGObject, Cairo/PyCairo e Matplotlib para abrir a interface e incorporar os gráficos.
- Sessão gráfica para usar a GUI. `testes.py` testa os callbacks da interface com substitutos das bibliotecas gráficas e pode ser executado sem abrir uma janela.

Execute os comandos abaixo **na pasta que contém `Simulador.py`**. O Linux é a plataforma exigida pelo enunciado. A instalação macOS e o uso pelo WSL 2 são opções adicionais.

## Instalar e executar no Linux (Ubuntu 24.04)

Instale as dependências pelo gerenciador de pacotes do Ubuntu:

```bash
sudo apt update
sudo apt install -y python3 python3-gi gir1.2-gtk-3.0 python3-gi-cairo python3-cairo python3-matplotlib
```

Em um terminal com sessão gráfica ativa, abra a interface:

```bash
python3 Simulador.py
```

O projeto foi testado com sucesso no Ubuntu 24.04: a suíte do repositório passou e a interface GTK foi exercitada pelo grupo via WSL 2. A abertura e o uso de gráficos exigem que o ambiente gráfico esteja disponível.

## Instalar e executar no macOS (Apple Silicon ou Intel)

Instale o [Homebrew](https://brew.sh/) conforme as instruções oficiais e, no Terminal, instale as fórmulas de [GTK 3](https://formulae.brew.sh/formula/gtk%2B3), [PyGObject](https://formulae.brew.sh/formula/pygobject3), [PyCairo](https://formulae.brew.sh/formula/py3cairo) e [Matplotlib](https://formulae.brew.sh/formula/python-matplotlib):

```bash
brew install gtk+3 pygobject3 py3cairo python-matplotlib
```

Verifique se **o mesmo `python3`** encontra GTK, Cairo e o canvas GTK3Agg do Matplotlib:

```bash
python3 -c 'import sys, gi, cairo, matplotlib; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk; from matplotlib.backends.backend_gtk3agg import FigureCanvasGTK3Agg; print(sys.executable, Gtk.get_major_version(), matplotlib.__version__)'
```

Se a verificação funcionar, na pasta do projeto execute:

```bash
python3 -B testes.py
python3 Simulador.py
```

Se ocorrer `ModuleNotFoundError: gi`, confira `which python3` e `brew --prefix`: o Python do macOS, de outro gerenciador ou de um ambiente virtual pode não reconhecer os pacotes do Homebrew. Se necessário, teste o interpretador do Homebrew com `"$(brew --prefix)/bin/python3"` no lugar de `python3`. Para erros de `cairo` ou `gi._gi_cairo`, confirme `brew list --versions py3cairo pygobject3` e repita o comando de verificação com o Python que reconhece esses pacotes. Evite misturar instalações de Python e não use `sudo pip` para contornar o problema.

A compatibilidade com macOS foi analisada no código e nas dependências, mas **a execução gráfica ainda não foi testada em um Mac real**. O funcionamento em Apple Silicon e Intel depende da versão do macOS e do ambiente instalado.

## Executar no Windows com WSL 2

Os testes Python foram executados com sucesso no Windows. A interface gráfica foi validada **no Ubuntu 24.04 pelo WSL 2**, não como aplicativo GTK nativo do Windows.

Se ainda não houver WSL 2, abra o PowerShell e instale a distribuição (a configuração inicial do WSL pode pedir privilégios de administrador e reinicialização):

```powershell
wsl --install -d Ubuntu-24.04
```

Após criar o usuário do Ubuntu, extraia o ZIP em uma pasta do Windows e abra o terminal da distribuição. Para um ZIP extraído em `Downloads`, entre na pasta principal do projeto pelo caminho `/mnt/c`; ajuste o nome do usuário e o local conforme necessário:

```bash
cd /mnt/c/Users/SEU_USUARIO/Downloads/TR1_Trabalho_Final_Luidgi_Arthur_Isaac
```

No terminal **Ubuntu**, instale as mesmas dependências da seção Linux e execute o programa:

```bash
sudo apt update
sudo apt install -y python3 python3-gi gir1.2-gtk-3.0 python3-gi-cairo python3-cairo python3-matplotlib
python3 Simulador.py
```

Para os testes, use `python3 -B testes.py`. A GUI depende do suporte a aplicativos gráficos do WSL 2 (WSLg). Não use os comandos `apt` no PowerShell.

## Utilizar a interface gráfica

1. No painel **Transmissor (TX)**, digite a mensagem no campo “Aplicação — Mensagem a enviar”.
2. Em **Configuração Geral**, escolha o tamanho máximo dos dados de cada quadro (1 a 64 bytes), o enquadramento e o controle de erro. O tamanho do EDC mostrado é calculado a partir dessa escolha.
3. Escolha a codificação de banda-base (NRZ-Polar, Manchester ou Bipolar) e, se quiser, uma portadora (ASK, FSK, 8PSK ou 32-QAM). Com “Nenhuma”, o meio recebe o sinal de banda-base.
4. Ajuste a média do ruído entre −2 e 2 V e o desvio padrão entre 0 e 2 V. Para começar sem ruído, mantenha ambos em `0`.
5. Clique em **Enviar** ou pressione Enter. Uma entrada vazia não inicia a simulação.

**Primeiro exemplo:** use as opções iniciais (contagem, CRC-32, NRZ-Polar e sem portadora), média `0`, desvio `0`, e envie `Olá, mundo!`. Com limite inicial de oito bytes por quadro, a mensagem ocupa dois quadros e deve aparecer integralmente no histórico RX.

O painel TX mostra bits da aplicação, quadros com EDC, bits enquadrados e gráficos de banda-base e portadora. O painel RX mostra bits recuperados, situação dos quadros, texto recebido e gráfico do sinal após o meio. Os gráficos mostram tensão em volts por amostra e exibem até 800 amostras. Quando não há portadora, o respectivo gráfico indica “Sem portadora”.

Na situação dos quadros, `ok` indica aceitação sem correção, `corrigido` indica correção pelo Hamming e `erro detectado (descartado)` indica rejeição pelo controle de erro. O número “recebidos” conta quadros que chegaram à verificação; quadros perdidos no desenquadramento podem não aparecer nessa lista. Se nenhum quadro for aceito, o histórico mostra “Nenhum quadro aceito”. Com ruído elevado, perda ou alteração da mensagem pode ser um resultado esperado da simulação. Se uma tentativa causar erro, a barra de status avisa quando os campos ainda exibem a transmissão anterior.

## Executar os testes automatizados

Na raiz do projeto:

```bash
python3 -B testes.py
```

A suíte **do repositório** cobre aplicação, enlace, física, meio, integração e callbacks da GUI sem abrir GTK. Nesta branch experimental, sua execução no Windows e no Ubuntu 24.04 (WSL 2) apresentou **63 OK, 0 falhas e 0 pendentes** em cada ambiente. Confira sempre o resumo impresso pela sua própria execução; essa contagem pode mudar se os testes forem alterados. Os testes sem janela não substituem a inspeção visual da interface.

## Reproduzir o experimento de ruído

```bash
python3 -B experimento_ruido.py
```

O script usa `Olá, mundo!`, quadros de até oito bytes e média de ruído `0` V. Executa 40 transmissões por condição para três configurações (contagem/CRC/NRZ, inserção de bytes/CRC/32-QAM e entrelaçamento/Hamming/8PSK) e quatro desvios padrão (`0`, `0.5`, `1.0` e `1.5` V): **480 transmissões** ao todo. Cada transmissão gera dois quadros TX, ou 80 por condição.

As sementes são fixadas no próprio script por `20261111 + 100 × índice_da_configuração + índice_do_desvio`. A saída informa quadros aceitos, corrigidos, rejeitados pelo controle de erro, quadros sem situação RX e textos recebidos exatamente. O experimento não grava arquivos. Os resultados do relatório descrevem a versão entregue; a mudança experimental do Hamming pode alterar os números desta branch. Nenhuma taxa medida garante desempenho em outros cenários.

## Estrutura dos arquivos

| Arquivo | Função |
|---|---|
| `Simulador.py` | Rotina principal, threads TX/RX e integração das camadas |
| `CamadaAplicacao.py` | Conversão entre texto UTF-8 e bits |
| `CamadaEnlace.py` | Divisão em quadros, enquadramento e controle de erros |
| `CamadaFisica.py` | Banda-base, portadora, demodulação e meio com ruído |
| `InterfaceGUI.py` | Janela GTK, configurações, chat, estados e gráficos |
| `testes.py` | Suíte automatizada do repositório |
| `experimento_ruido.py` | Experimento reproduzível com sementes fixas |
| `relatorio/relatorio_final.tex` | Fonte editável do relatório |
| `relatorio/relatorio_final.pdf` | Relatório para leitura e revisão |
| `relatorio/secao_camada_enlace.md` | Seção individual de enlace |
| `relatorio/secao_camada_fisica.md` | Seção individual de física |

O trabalho foi desenvolvido nas branches `camada-enlace`, `camada-fisica` e `aplicacao-interface`; `integracao-final` reúne as implementações. A convenção registrada pelo grupo é manter a `main` funcional e integrar mudanças nela por Pull Request, após revisão e execução de `python3 -B testes.py` sem falhas ou pendências. `Simulador.py`, `testes.py` e este README são arquivos compartilhados, sem atribuição individual de todas as alterações.

## Integrantes e responsabilidades

| Integrante | Matrícula | Responsabilidade documentada |
|---|---|---|
| Luidgi Varela Carneiro | 231011669 | Camada de Enlace; preparação e integração da versão conjunta |
| Arthur Souza Chagas | 221037385 | Camada Física e meio de comunicação com ruído |
| Isaac Junior Araujo Gomes | 231025270 | Camada de Aplicação e interface GTK |

O relatório final descreve as atividades, decisões de projeto, testes e limitações com mais detalhes.
