"""
Interface gráfica do simulador (GTK 3 + gráficos com matplotlib).

A janela segue a Figura 1 do enunciado:
    - configuração geral no topo (tamanho do quadro, tamanho do EDC,
      enquadramento, detecção/correção, modulação digital, modulação
      analógica e ruído: média e desvio padrão);
    - lado do transmissor (TX) à esquerda e do receptor (RX) à direita;
    - para cada camada (aplicação, enlace, física) são mostradas as
      saídas de bits e os gráficos dos sinais.

Esta interface não implementa nenhum protocolo: ela lê as opções,
chama a função simular() do Simulador e mostra o resultado.
"""

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from matplotlib.figure import Figure
from matplotlib.backends.backend_gtk3agg import FigureCanvasGTK3Agg

# Quantidade máxima de amostras exibidas nos gráficos para manter a leitura limpa
LIMITE_AMOSTRAS = 800


def formatar_bits(bits):
    """Agrupa uma lista de bits de 8 em 8 separados por espaço."""
    if not bits:
        return ""
    blocos = []
    for i in range(0, len(bits), 8):
        pedaco = bits[i:i + 8]
        blocos.append("".join(str(b) for b in pedaco))
    return " ".join(blocos)


def formatar_quadros(quadros):
    """Mostra um quadro por linha com os bits agrupados de 8 em 8."""
    if not quadros:
        return ""
    linhas = []
    for indice, quadro in enumerate(quadros, start=1):
        linhas.append(f"Quadro {indice}: {formatar_bits(quadro)}")
    return "\n".join(linhas)


class JanelaSimulador(Gtk.Window):
    """Janela principal do simulador com painéis de configuração, TX e RX."""

    def __init__(self, simular, config_padrao, opcoes, tamanho_edc):
        super().__init__(title="Simulador TR1 — Camadas Física e de Enlace")
        self.set_default_size(1200, 820)
        self.set_border_width(8)

        self.simular = simular
        self.config_padrao = config_padrao
        self.opcoes = opcoes
        self.tamanho_edc = tamanho_edc
        self.combos = {}
        self.tem_resultado_anterior = False

        caixa_principal = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.add(caixa_principal)

        # 1. Topo: Configuração Geral
        painel_config = self.criar_painel_configuracao()
        caixa_principal.pack_start(painel_config, False, False, 0)

        # 2. Centro: Transmissor (esquerda) e Receptor (direita)
        painel_tx_rx = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        painel_tx_rx.set_homogeneous(True)
        caixa_principal.pack_start(painel_tx_rx, True, True, 0)

        quadro_tx = self.criar_painel_transmissor()
        quadro_rx = self.criar_painel_receptor()
        painel_tx_rx.pack_start(quadro_tx, True, True, 0)
        painel_tx_rx.pack_start(quadro_rx, True, True, 0)

        # 3. Rodapé: Barra de status
        self.rotulo_status = Gtk.Label(label="Pronto para simular.")
        self.rotulo_status.set_xalign(0.0)
        caixa_principal.pack_start(self.rotulo_status, False, False, 2)

        self.atualizar_rotulo_edc()

    def criar_combo(self, chave):
        """Cria um ComboBoxText preenchido com as opções da chave informada."""
        combo = Gtk.ComboBoxText()
        valor_inicial = self.config_padrao[chave]
        for valor, texto in self.opcoes[chave]:
            combo.append(valor, texto)
        combo.set_active_id(valor_inicial)
        self.combos[chave] = combo
        return combo

    def criar_caixa_texto(self, altura_minima=55):
        """Cria um TextView somente leitura dentro de uma janela com rolagem."""
        rolagem = Gtk.ScrolledWindow()
        rolagem.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        rolagem.set_size_request(-1, altura_minima)
        rolagem.set_shadow_type(Gtk.ShadowType.IN)

        visao_texto = Gtk.TextView()
        visao_texto.set_editable(False)
        visao_texto.set_cursor_visible(False)
        visao_texto.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        visao_texto.set_monospace(True)
        rolagem.add(visao_texto)
        return rolagem, visao_texto.get_buffer()

    def criar_grafico(self, titulo_inicial):
        """Cria uma figura do matplotlib embutida em um widget do GTK."""
        figura = Figure(figsize=(5, 2.0), dpi=85)
        eixo = figura.add_subplot(111)
        eixo.set_title(titulo_inicial, fontsize=9)
        eixo.set_xlabel("amostras", fontsize=8)
        eixo.set_ylabel("Tensão (V)", fontsize=8)
        eixo.tick_params(labelsize=8)
        figura.tight_layout()

        canvas = FigureCanvasGTK3Agg(figura)
        canvas.set_size_request(-1, 165)
        return canvas, figura, eixo

    def criar_painel_configuracao(self):
        """Monta o quadro superior com todos os parâmetros da simulação."""
        quadro = Gtk.Frame(label="Configuração Geral")
        grade = Gtk.Grid(column_spacing=12, row_spacing=6)
        grade.set_border_width(8)
        quadro.add(grade)

        # Linha 0: Tamanho máximo do quadro e Tamanho do EDC
        rotulo_tam = Gtk.Label(label="Tamanho máx. do quadro (bytes):")
        rotulo_tam.set_xalign(0.0)
        ajuste_tam = Gtk.Adjustment(
            value=self.config_padrao["tamanho_quadro"],
            lower=1, upper=64, step_increment=1, page_increment=8
        )
        self.spin_tamanho_quadro = Gtk.SpinButton(adjustment=ajuste_tam, climb_rate=1, digits=0)
        self.spin_tamanho_quadro.connect("value-changed", self.ao_mudar_config_edc)

        self.rotulo_edc = Gtk.Label(label="Tamanho do EDC: - bits")
        self.rotulo_edc.set_xalign(0.0)

        grade.attach(rotulo_tam, 0, 0, 1, 1)
        grade.attach(self.spin_tamanho_quadro, 1, 0, 1, 1)
        grade.attach(self.rotulo_edc, 2, 0, 2, 1)

        # Linha 1: Enquadramento e Detecção/Correção
        rotulo_enq = Gtk.Label(label="Tipo de enquadramento:")
        rotulo_enq.set_xalign(0.0)
        combo_enq = self.criar_combo("enquadramento")

        rotulo_erro = Gtk.Label(label="Tipo de detecção/correção:")
        rotulo_erro.set_xalign(0.0)
        combo_erro = self.criar_combo("controle_erro")
        combo_erro.connect("changed", self.ao_mudar_config_edc)

        grade.attach(rotulo_enq, 0, 1, 1, 1)
        grade.attach(combo_enq, 1, 1, 1, 1)
        grade.attach(rotulo_erro, 2, 1, 1, 1)
        grade.attach(combo_erro, 3, 1, 1, 1)

        # Linha 2: Modulação digital (banda-base) e Modulação analógica (portadora)
        rotulo_bb = Gtk.Label(label="Modulação digital (banda-base):")
        rotulo_bb.set_xalign(0.0)
        combo_bb = self.criar_combo("banda_base")

        rotulo_port = Gtk.Label(label="Modulação analógica (portadora):")
        rotulo_port.set_xalign(0.0)
        combo_port = self.criar_combo("portadora")

        grade.attach(rotulo_bb, 0, 2, 1, 1)
        grade.attach(combo_bb, 1, 2, 1, 1)
        grade.attach(rotulo_port, 2, 2, 1, 1)
        grade.attach(combo_port, 3, 2, 1, 1)

        # Linha 3: Ruído (média e desvio padrão)
        rotulo_media = Gtk.Label(label="Ruído — Média (V):")
        rotulo_media.set_xalign(0.0)
        ajuste_media = Gtk.Adjustment(
            value=self.config_padrao["ruido_media"],
            lower=-2.0, upper=2.0, step_increment=0.05, page_increment=0.2
        )
        self.spin_ruido_media = Gtk.SpinButton(adjustment=ajuste_media, climb_rate=0.05, digits=2)

        rotulo_desvio = Gtk.Label(label="Ruído — Desvio padrão (V):")
        rotulo_desvio.set_xalign(0.0)
        ajuste_desvio = Gtk.Adjustment(
            value=self.config_padrao["ruido_desvio"],
            lower=0.0, upper=2.0, step_increment=0.05, page_increment=0.2
        )
        self.spin_ruido_desvio = Gtk.SpinButton(adjustment=ajuste_desvio, climb_rate=0.05, digits=2)

        grade.attach(rotulo_media, 0, 3, 1, 1)
        grade.attach(self.spin_ruido_media, 1, 3, 1, 1)
        grade.attach(rotulo_desvio, 2, 3, 1, 1)
        grade.attach(self.spin_ruido_desvio, 3, 3, 1, 1)

        return quadro

    def criar_painel_transmissor(self):
        """Monta o quadro esquerdo com as camadas do Transmissor (TX)."""
        quadro = Gtk.Frame(label="Transmissor (TX)")
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caixa.set_border_width(8)
        quadro.add(caixa)

        # Camada de Aplicação TX
        rotulo_ap = Gtk.Label(label="Aplicação — Mensagem a enviar:")
        rotulo_ap.set_xalign(0.0)
        caixa.pack_start(rotulo_ap, False, False, 0)

        linha_entrada = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.campo_mensagem = Gtk.Entry()
        self.campo_mensagem.set_placeholder_text("Digite a mensagem do chat...")
        self.campo_mensagem.connect("activate", self.ao_clicar_enviar)
        botao_enviar = Gtk.Button(label="Enviar")
        botao_enviar.connect("clicked", self.ao_clicar_enviar)

        linha_entrada.pack_start(self.campo_mensagem, True, True, 0)
        linha_entrada.pack_start(botao_enviar, False, False, 0)
        caixa.pack_start(linha_entrada, False, False, 0)

        rotulo_bits_ap = Gtk.Label(label="Bits da aplicação (TX):")
        rotulo_bits_ap.set_xalign(0.0)
        caixa.pack_start(rotulo_bits_ap, False, False, 0)
        rolagem_bits_ap, self.buf_tx_bits_ap = self.criar_caixa_texto(45)
        caixa.pack_start(rolagem_bits_ap, False, False, 0)

        # Camada de Enlace TX
        rotulo_quadros = Gtk.Label(label="Enlace — Quadros com controle de erro (EDC):")
        rotulo_quadros.set_xalign(0.0)
        caixa.pack_start(rotulo_quadros, False, False, 0)
        rolagem_quadros, self.buf_tx_quadros_edc = self.criar_caixa_texto(55)
        caixa.pack_start(rolagem_quadros, False, False, 0)

        rotulo_enq = Gtk.Label(label="Enlace — Bits enquadrados:")
        rotulo_enq.set_xalign(0.0)
        caixa.pack_start(rotulo_enq, False, False, 0)
        rolagem_enq, self.buf_tx_enquadrados = self.criar_caixa_texto(45)
        caixa.pack_start(rolagem_enq, False, False, 0)

        # Camada Física TX
        rotulo_fis = Gtk.Label(label="Física — Sinais transmitidos:")
        rotulo_fis.set_xalign(0.0)
        caixa.pack_start(rotulo_fis, False, False, 0)

        self.canvas_tx_bb, self.fig_tx_bb, self.ax_tx_bb = self.criar_grafico("TX — Banda-base")
        caixa.pack_start(self.canvas_tx_bb, True, True, 0)

        self.canvas_tx_port, self.fig_tx_port, self.ax_tx_port = self.criar_grafico("TX — Portadora")
        caixa.pack_start(self.canvas_tx_port, True, True, 0)

        return quadro

    def criar_painel_receptor(self):
        """Monta o quadro direito com as camadas do Receptor (RX)."""
        quadro = Gtk.Frame(label="Receptor (RX)")
        caixa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        caixa.set_border_width(8)
        quadro.add(caixa)

        # Camada de Aplicação RX
        rotulo_hist = Gtk.Label(label="Aplicação — Histórico de mensagens recebidas:")
        rotulo_hist.set_xalign(0.0)
        caixa.pack_start(rotulo_hist, False, False, 0)
        rolagem_hist, self.buf_rx_historico = self.criar_caixa_texto(65)
        caixa.pack_start(rolagem_hist, False, False, 0)

        rotulo_bits_ap = Gtk.Label(label="Bits entregues à aplicação (RX):")
        rotulo_bits_ap.set_xalign(0.0)
        caixa.pack_start(rotulo_bits_ap, False, False, 0)
        rolagem_bits_ap, self.buf_rx_bits_ap = self.criar_caixa_texto(45)
        caixa.pack_start(rolagem_bits_ap, False, False, 0)

        # Camada de Enlace RX
        self.rotulo_contagem_quadros = Gtk.Label(label="Enlace — Quadros enviados: 0 | recebidos: 0")
        self.rotulo_contagem_quadros.set_xalign(0.0)
        caixa.pack_start(self.rotulo_contagem_quadros, False, False, 0)
        rolagem_sit, self.buf_rx_situacao = self.criar_caixa_texto(55)
        caixa.pack_start(rolagem_sit, False, False, 0)

        # Camada Física RX
        rotulo_bits_fis = Gtk.Label(label="Física — Bits recuperados do sinal:")
        rotulo_bits_fis.set_xalign(0.0)
        caixa.pack_start(rotulo_bits_fis, False, False, 0)
        rolagem_fis, self.buf_rx_bits_fis = self.criar_caixa_texto(45)
        caixa.pack_start(rolagem_fis, False, False, 0)

        rotulo_sinal_rx = Gtk.Label(label="Física — Sinal recebido do meio:")
        rotulo_sinal_rx.set_xalign(0.0)
        caixa.pack_start(rotulo_sinal_rx, False, False, 0)

        self.canvas_rx_sinal, self.fig_rx_sinal, self.ax_rx_sinal = self.criar_grafico("RX — Sinal recebido")
        caixa.pack_start(self.canvas_rx_sinal, True, True, 0)

        return quadro

    def ao_mudar_config_edc(self, _widget):
        """Callback disparado quando o tamanho do quadro ou o controle de erro muda."""
        self.atualizar_rotulo_edc()

    def atualizar_rotulo_edc(self):
        """Atualiza o texto do rótulo de tamanho do EDC usando a função recebida."""
        tipo_erro = self.combos["controle_erro"].get_active_id()
        tam_quadro = self.spin_tamanho_quadro.get_value_as_int()
        bits_edc = self.tamanho_edc(tipo_erro, tam_quadro)
        if tipo_erro == "hamming":
            self.rotulo_edc.set_text(f"Tamanho do EDC: até {bits_edc} bits")
        else:
            self.rotulo_edc.set_text(f"Tamanho do EDC: {bits_edc} bits")

    def ler_configuracao(self):
        """Monta o dicionário de configuração a partir dos controles da tela."""
        return {
            "tamanho_quadro": int(self.spin_tamanho_quadro.get_value_as_int()),
            "enquadramento": self.combos["enquadramento"].get_active_id(),
            "controle_erro": self.combos["controle_erro"].get_active_id(),
            "banda_base": self.combos["banda_base"].get_active_id(),
            "portadora": self.combos["portadora"].get_active_id(),
            "ruido_media": float(self.spin_ruido_media.get_value()),
            "ruido_desvio": float(self.spin_ruido_desvio.get_value()),
        }

    def desenhar_grafico(self, eixo, canvas, amostras, titulo, texto_vazio=None):
        """Plota até LIMITE_AMOSTRAS pontos ou mostra um aviso centralizado."""
        eixo.clear()
        eixo.set_title(titulo, fontsize=9)
        eixo.set_xlabel("amostras", fontsize=8)
        eixo.set_ylabel("Tensão (V)", fontsize=8)
        eixo.tick_params(labelsize=8)

        if amostras is None:
            mensagem = texto_vazio if texto_vazio else "Sem sinal"
            eixo.text(0.5, 0.5, mensagem, ha="center", va="center", transform=eixo.transAxes)
        else:
            recorte = amostras[:LIMITE_AMOSTRAS]
            eixo.plot(recorte, linewidth=1.0)
            eixo.grid(True, linestyle="--", alpha=0.4)

        canvas.draw()

    def formatar_situacao_quadros(self, situacoes):
        """Formata a situação de cada quadro verificado no receptor."""
        if not situacoes:
            return "Nenhum quadro recebido."
        linhas = []
        for indice, situacao in enumerate(situacoes, start=1):
            if situacao == "erro_detectado":
                detalhe = "erro detectado (descartado)"
            elif situacao == "corrigido":
                detalhe = "corrigido (Hamming)"
            else:
                detalhe = "ok"
            linhas.append(f"Quadro {indice}: {detalhe}")
        return "\n".join(linhas)

    def adicionar_ao_historico(self, texto_recebido):
        """Acumula a nova mensagem recebida no histórico do chat RX."""
        iter_fim = self.buf_rx_historico.get_end_iter()
        if self.buf_rx_historico.get_char_count() > 0:
            self.buf_rx_historico.insert(iter_fim, "\n")
            iter_fim = self.buf_rx_historico.get_end_iter()
        self.buf_rx_historico.insert(iter_fim, f"RX: {texto_recebido}")

    def ao_clicar_enviar(self, _widget):
        """Executa a simulação e atualiza todos os campos e gráficos da janela."""
        texto = self.campo_mensagem.get_text()
        if not texto.strip():
            self.rotulo_status.set_text("Digite uma mensagem antes de enviar.")
            return

        config = self.ler_configuracao()
        resultado = self.simular(texto, config)

        if "erro" in resultado:
            aviso = f"Erro na simulação: {resultado['erro']}"
            if self.tem_resultado_anterior:
                aviso += " Os campos e gráficos mostram a transmissão anterior."
            self.rotulo_status.set_text(aviso)
            return

        # Preenche os campos do Transmissor (TX)
        self.buf_tx_bits_ap.set_text(formatar_bits(resultado.get("tx_bits_aplicacao", [])))
        self.buf_tx_quadros_edc.set_text(formatar_quadros(resultado.get("tx_quadros_com_edc", [])))
        self.buf_tx_enquadrados.set_text(formatar_bits(resultado.get("tx_bits_enquadrados", [])))

        nome_bb = self.combos["banda_base"].get_active_text()
        self.desenhar_grafico(
            self.ax_tx_bb, self.canvas_tx_bb,
            resultado.get("tx_sinal_banda_base"),
            f"TX — Banda-base ({nome_bb})"
        )

        sinal_portadora = resultado.get("tx_sinal_portadora")
        nome_port = self.combos["portadora"].get_active_text()
        self.desenhar_grafico(
            self.ax_tx_port, self.canvas_tx_port,
            sinal_portadora,
            f"TX — Portadora ({nome_port})",
            texto_vazio="Sem portadora"
        )

        # Preenche os campos do Receptor (RX)
        quadros_tx = resultado.get("tx_quadros_com_edc", [])
        situacoes_rx = resultado.get("rx_situacao_quadros", [])
        self.rotulo_contagem_quadros.set_text(
            f"Enlace — Quadros enviados: {len(quadros_tx)} | recebidos: {len(situacoes_rx)}"
        )
        self.buf_rx_situacao.set_text(self.formatar_situacao_quadros(situacoes_rx))
        self.buf_rx_bits_fis.set_text(formatar_bits(resultado.get("rx_bits_fisica", [])))
        self.buf_rx_bits_ap.set_text(formatar_bits(resultado.get("rx_bits_aplicacao", [])))

        texto_rx = resultado.get("rx_texto", "")
        bits_aceitos = resultado.get("rx_bits_aplicacao", [])
        if bits_aceitos:
            self.adicionar_ao_historico(texto_rx)
        else:
            self.adicionar_ao_historico("Nenhum quadro aceito")

        titulo_rx = "RX — Sinal recebido (sem ruído)"
        if config["ruido_media"] != 0 or config["ruido_desvio"] != 0:
            titulo_rx = "RX — Sinal recebido (com ruído)"
        self.desenhar_grafico(
            self.ax_rx_sinal, self.canvas_rx_sinal,
            resultado.get("rx_sinal_recebido"),
            titulo_rx
        )

        # Atualiza a barra de status conforme o resultado da transmissão
        if not bits_aceitos:
            self.rotulo_status.set_text("Nenhum quadro aceito; mensagem não recuperada.")
        elif texto_rx == texto and len(situacoes_rx) == len(quadros_tx):
            self.rotulo_status.set_text("Mensagem recebida corretamente.")
        else:
            self.rotulo_status.set_text("Transmissão concluída com alterações ou perda de quadros.")
        self.tem_resultado_anterior = True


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
    janela = JanelaSimulador(simular, config_padrao, opcoes, tamanho_edc)
    janela.connect("destroy", Gtk.main_quit)
    janela.show_all()
    Gtk.main()
